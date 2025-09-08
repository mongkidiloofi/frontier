# File: services/openalex_service.py

# In the OpenAlexService class:

# TODO (Sprint Z): Performance Refactor for Author Ingestion.
# The current implementation is robust and correct, but can be significantly
# optimized for speed when ingesting a large number of new authors.
# Two bottlenecks exist:
#
# 1. Sequential Venue Count Calculation: In `_create_new_author_from_api`, the
#    call to `_calculate_top_tier_venue_count` is awaited sequentially for each new
#    author. A future refactor should decouple author creation from venue counting,
#    allowing all venue counts to be fetched concurrently using `asyncio.gather`.
#
# 2. Inefficient Substring Matching: In `_calculate_top_tier_venue_count`, the logic
#    iterates through all known venue variations for each venue an author has published
#    in (`for group in groups: for variation in ALL_VENUE_VARIATIONS:`).
#    This can be made much faster by compiling a single, large regex of all variations
#    and using `re.search()` once per venue.
#
# These changes are deferred to a later sprint to ensure stability of this
# critical service.

import asyncio
import httpx
import logging
import os
import re
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from model.author import Author
from services.config import LOGGING_CONFIG, ALL_VENUE_VARIATIONS

logging.basicConfig(**LOGGING_CONFIG)

class OpenAlexService:
    def __init__(self):
        mailto = os.getenv("OPENALEX_MAILTO")
        if not mailto:
            logging.critical("FATAL: OPENALEX_MAILTO environment variable must be set.")
            raise ValueError("FATAL: OPENALEX_MAILTO environment variable must be set.")

        self.client = httpx.AsyncClient(
            base_url="https://api.openalex.org",
            params={"mailto": mailto},
            timeout=30.0,
            limits=httpx.Limits(max_connections=10, max_keepalive_connections=5)
        )
        logging.info("OpenAlexService initialized.")

    async def _calculate_top_tier_venue_count(self, openalex_id: str) -> int:
        """
        Calculates the number of papers an author has published in top-tier venues.
        This version uses robust substring matching to handle variations in venue names
        from the OpenAlex API (e.g., inclusion of years, prefixes like 'IEEE/CVF').
        """
        if not ALL_VENUE_VARIATIONS:
            return 0
        try:
            params = {'filter': f"author.id:https://openalex.org/{openalex_id}", 'group_by': 'primary_location.source.id'}
            response = await self.client.get("/works", params=params)
            response.raise_for_status()
            data = response.json()
            top_tier_count = 0
            groups = data.get('group_by', [])
            
            for group in groups:
                venue_name = group.get('key_display_name', '').lower().strip()
                if not venue_name:
                    continue

                # NEW ROBUST LOGIC: Check if any known variation is a substring of the OpenAlex venue name.
                is_top_tier = False
                for variation in ALL_VENUE_VARIATIONS:
                    if variation in venue_name:
                        is_top_tier = True
                        break  # Found a match, no need to check other variations for this group
                
                if is_top_tier:
                    top_tier_count += group.get('count', 0)

            logging.info(f"Calculated top-tier venue count for author {openalex_id}: {top_tier_count}")
            return top_tier_count
        except Exception as e:
            logging.error(f"Error calculating venue count for {openalex_id}: {e}", exc_info=True)
            return 0

    async def _fetch_author_data_from_openalex(self, name: str) -> dict | None:
        filter_value = f'display_name.search:"{name}"'
        try:
            params = {'filter': filter_value, 'per-page': 1}
            response = await self.client.get("/authors", params=params)
            response.raise_for_status()
            data = response.json()
            return data if data.get('meta', {}).get('count', 0) > 0 else None
        except Exception as e:
            logging.error(f"Error fetching author data for '{name}': {e}", exc_info=True)
            return None

    async def _create_new_author_from_api(self, name: str) -> Author:
        """
        Fetches data for a new author. If exactly one match is found, it populates the full
        author details. Otherwise, it creates a simple provisional placeholder.
        """
        response_data = await self._fetch_author_data_from_openalex(name)

        # Only proceed with full data extraction for an unambiguous, single result.
        if response_data and response_data['meta']['count'] == 1:
            author_data = response_data['results'][0]
            openalex_id = (author_data.get('id') or '').split('/')[-1] or None
            
            summary_stats = author_data.get('summary_stats', {})
            display_name = author_data.get('display_name', name)
            h_index = summary_stats.get('h_index')
            cited_by_count = author_data.get('cited_by_count')

            logging.info(f"Fetched stats for '{display_name}' (ID: {openalex_id}): h-index={h_index}, cited_by_count={cited_by_count}")

            new_author = Author(
                display_name=display_name,
                openalex_id=openalex_id,
                is_provisional=False, # Exactly one match, so not provisional.
                h_index=h_index,
                cited_by_count=cited_by_count
            )
            
            if openalex_id:
                new_author.top_tier_venue_count = await self._calculate_top_tier_venue_count(openalex_id)
        else:
            # This block handles both "not found" (response_data is None)
            # and "ambiguous" (count is 0 or > 1).
            if response_data: # Ambiguous case
                count = response_data['meta']['count']
                logging.warning(f"Ambiguous author name '{name}'. Found {count} matches. Creating a provisional placeholder.")
            else: # Not found case
                logging.info(f"No OpenAlex data for '{name}'. Creating a provisional placeholder record.")
            
            # For any non-unique match, create a simple placeholder for later reconciliation.
            new_author = Author(display_name=name, is_provisional=True)
            
        return new_author

    async def get_or_create_author_models(self, session: AsyncSession, author_names: list[str]) -> list[Author]:
        if not author_names:
            return []
        
        author_map = {}
        names_to_fetch = set(name.strip() for name in author_names)

        stmt = select(Author).where(Author.display_name.in_(names_to_fetch))
        existing_authors = (await session.execute(stmt)).scalars().all()
        
        for author in existing_authors:
            author_map[author.display_name] = author
            names_to_fetch.discard(author.display_name)

        if names_to_fetch:
            tasks = [self._create_new_author_from_api(name) for name in names_to_fetch]
            new_author_objects = await asyncio.gather(*tasks)

            if new_author_objects:
                session.add_all(new_author_objects)
                await session.flush()
                for author in new_author_objects:
                    author_map[author.display_name] = author

        return [author_map[name.strip()] for name in author_names if name.strip() in author_map]

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        if self.client and not self.client.is_closed:
            logging.info("Closing httpx client for OpenAlexService.")
            await self.client.aclose()

openalex_service = OpenAlexService()