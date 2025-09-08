# File: backend/services/openreview_fetcher.py

# In _full_sync_venue:
# TODO (Sprint X): Refactor for performance at scale.
# Currently, this function checks for existing papers on a page-by-page basis (N+1 queries).
# A future optimization would be to fetch all note IDs from the API first, then perform a
# single, bulk `SELECT` against the DB to find which papers are new. This would be more
# efficient for venues with a very large number of pages.

# In _sync_venue:
# TODO (Sprint X): Refactor for testability.
# Currently, each sync strategy method creates its own DB session.
# A future architectural improvement would be to create the session here in _sync_venue
# and pass it down as an argument. This would make the child methods easier to unit test
# with a mock session.

import asyncio
import logging
import openreview
import openreview.api
import os
import datetime
from sqlalchemy import select
from sqlalchemy.orm import Session # Keep for type hinting

# --- Project Imports ---
from model.database import SessionMaker
from model.paper import Paper
from model.job_tracker import JobTracker
from services.config import (
    LOGGING_CONFIG, DB_COMMIT_BATCH_SIZE, OPENREVIEW_VENUE_CONFIGS,
    OPENREVIEW_API_PAGE_SIZE, VenueType, SyncStrategy, CategoryLogic # --- CHANGE: Import CategoryLogic ---
)

logging.basicConfig(**LOGGING_CONFIG)

class OpenReviewFetcher:
    def __init__(self):
        or_user = os.getenv("OPENREVIEW_USER")
        or_pass = os.getenv("OPENREVIEW_PASS")
        if not or_user or not or_pass:
            raise ValueError("OPENREVIEW_USER and OPENREVIEW_PASS must be set.")
        self.client = openreview.api.OpenReviewClient(
            baseurl='https://api2.openreview.net',
            username=or_user,
            password=or_pass
        )
        logging.info("Initialized OpenReviewFetcher with openreview.api.OpenReviewClient.")

    def _generate_full_venue_list(self) -> list:
        full_list, current_year = [], datetime.datetime.now().year
        for config in OPENREVIEW_VENUE_CONFIGS:
            if config.type == VenueType.CONFERENCE:
                start_year = config.start_year or current_year
                for year in range(start_year, current_year + 1):
                    if '{base}' in config.venueid_pattern:
                        venueid = config.venueid_pattern.format(base=config.name_prefix, year=year)
                    else:
                        venueid = config.venueid_pattern.format(year=year)
                    full_list.append({**vars(config), 'name': f"{config.display_name} {year}", 'venueid': venueid})
            elif config.type == VenueType.JOURNAL:
                full_list.append({**vars(config), 'name': config.display_name, 'venueid': config.name_prefix})
        all_years = {c.start_year for c in OPENREVIEW_VENUE_CONFIGS if c.start_year}
        min_year = min(all_years) if all_years else current_year
        logging.info(f"Generated {len(full_list)} venues to process for years {min_year}-{current_year}.")
        return full_list

    async def _fetch_notes_page(self, params: dict) -> list[openreview.Note]:
        try:
            notes_batch = await asyncio.to_thread(self.client.get_notes, **params)
            return notes_batch
        except openreview.OpenReviewException as e:
            logging.error(f"OpenReview API error fetching notes with params {params}: {e}")
        except Exception as e:
            logging.error(f"Generic error fetching notes with params {params}: {e}", exc_info=True)
        return []
    
    def _is_paper_accepted(self, note: openreview.Note, config: dict) -> bool:
        note_content_venueid = note.content.get('venueid', {}).get('value')
        return note_content_venueid == config['venueid']

    def _find_paper_category(self, note_content: dict) -> str | None:
        venue_string = note_content.get('venue', {}).get('value', '').lower()
        if 'oral' in venue_string: return 'Oral'
        if 'spotlight' in venue_string: return 'Spotlight'
        if 'poster' in venue_string: return 'Poster'
        # The certifications check is a fallback/general purpose, not strictly for venue_string parsing
        certifications = note_content.get('certifications', {}).get('value', [])
        for cert in certifications:
            if 'certification' in cert.lower(): return cert
        return None

    def _sanitize_string(self, text: str | None) -> str | None:
        if text is None: return None
        return text.replace('\0', '')

    def _get_publication_date(self, note, config) -> datetime.date:
        if note.pdate:
            return datetime.datetime.fromtimestamp(note.pdate / 1000).date()
        try:
            year_str = config['name'].split()[-1]
            year = int(year_str)
            return datetime.date(year, 1, 1)
        except (ValueError, IndexError):
            return datetime.date.today()

    # --- CHANGE: Integrate CategoryLogic into _parse_note_to_paper ---
    def _parse_note_to_paper(self, note, config) -> Paper | None:
        note_content = note.content
        raw_title = note_content.get('title', {}).get('value')
        raw_authors_list = note_content.get('authors', {}).get('value')
        if not raw_title or not raw_authors_list: return None

        title = self._sanitize_string(raw_title)
        authors_json_data = [{'name': self._sanitize_string(author)} for author in raw_authors_list]
        abstract = self._sanitize_string(note_content.get('abstract', {}).get('value'))
        raw_keywords_value = note_content.get('keywords', {}).get('value')
        initial_keywords = []
        if isinstance(raw_keywords_value, str): initial_keywords = [raw_keywords_value]
        elif isinstance(raw_keywords_value, list): initial_keywords = raw_keywords_value
        final_keywords = []
        for item in initial_keywords:
            if not isinstance(item, str): continue
            split_items = [tag.strip() for tag in item.replace(';', ',').split(',')]
            final_keywords.extend(split_items)
        keywords = [self._sanitize_string(kw).lower() for kw in final_keywords if self._sanitize_string(kw)]
        
        # --- Category Extraction Logic ---
        category = None
        category_logic = config.get('category_logic') # config is a dict, so use .get()
        category_field_name = config.get('category_field_name') # config is a dict

        if category_logic == CategoryLogic.PARSE_FROM_VENUE_STRING:
            category = self._find_paper_category(note_content)
        elif category_logic == CategoryLogic.PARSE_FROM_DIRECT_FIELD and category_field_name:
            # Example: for journals, category might be in 'certifications'
            field_value = note_content.get(category_field_name, {}).get('value')
            if isinstance(field_value, list):
                # If it's a list (like certifications), take the first meaningful entry
                for item in field_value:
                    if isinstance(item, str) and item.strip():
                        category = item.strip()
                        break
            elif isinstance(field_value, str) and field_value.strip():
                category = field_value.strip()
        
        # Default fallback if no specific logic applies or if it returns None
        if not category:
            category = None # Ensure it's None if not found, not an empty string
        else:
            category = category.title() # Capitalize first letter if found

        return Paper(
            source='openreview', source_id=note.id, title=title,
            authors_json=authors_json_data, abstract=abstract,
            paper_url=f"https://openreview.net/forum?id={note.id}",
            pdf_url=f"https://openreview.net{note_content.get('pdf',{}).get('value')}" if note_content.get('pdf') else None,
            venue_or_category=config['name'], year_or_date=self._get_publication_date(note, config),
            keywords=keywords, category=category
        )

    async def _full_sync_venue(self, config):
        papers_to_commit = []
        offset = 0
        async with SessionMaker() as session:
            while True:
                params = {'invitation': f"{config['venueid']}/-/Submission", 'limit': OPENREVIEW_API_PAGE_SIZE, 'offset': offset, 'sort': 'pdate:desc'}
                notes_batch = await self._fetch_notes_page(params)
                if not notes_batch:
                    logging.info(f"Reached end of API results for '{config['name']}'."); break
                
                accepted_notes = [note for note in notes_batch if self._is_paper_accepted(note, config)]
                if not accepted_notes:
                    offset += len(notes_batch)
                    continue

                batch_ids = {note.id for note in accepted_notes}
                stmt = select(Paper.source_id).where(Paper.source_id.in_(batch_ids))
                existing_ids = {row[0] for row in await session.execute(stmt)}
                new_notes_in_batch = [note for note in accepted_notes if note.id not in existing_ids]

                if new_notes_in_batch:
                    new_papers = [p for p in [self._parse_note_to_paper(n, config) for n in new_notes_in_batch] if p]
                    papers_to_commit.extend(new_papers)
                
                if len(new_notes_in_batch) < len(accepted_notes):
                    logging.info(f"Found existing papers on page at offset {offset} for '{config['name']}'. Stopping sync."); break
                
                offset += len(notes_batch)
            
            if not papers_to_commit:
                logging.info(f"No new accepted papers to add for '{config['name']}'."); return

            logging.info(f"Found {len(papers_to_commit)} new accepted papers for '{config['name']}'. Committing to DB in batches...")
            for i in range(0, len(papers_to_commit), DB_COMMIT_BATCH_SIZE):
                batch = papers_to_commit[i:i + DB_COMMIT_BATCH_SIZE]
                try:
                    session.add_all(batch)
                    await session.commit()
                except Exception as e:
                    await session.rollback()
                    logging.error(f"DB commit failed for batch in '{config['name']}': {e}")
            logging.info(f"Finished committing papers for '{config['name']}'.")

    async def _incremental_sync_journal(self, config):
        job_name = f"openreview_fetcher_{config['display_name']}"
        async with SessionMaker() as session:
            try:
                hwm_result = await session.get(JobTracker, job_name)
                hwm_id = hwm_result.last_processed_marker if hwm_result else None
                logging.info(f"Journal '{config['name']}': Current HWM is {hwm_id}")
                
                new_papers_found = []
                offset = 0
                while True:
                    params = {'invitation': f"{config['venueid']}/-/Submission", 'limit': OPENREVIEW_API_PAGE_SIZE, 'offset': offset, 'sort': 'pdate:desc'}
                    notes_batch = await self._fetch_notes_page(params)
                    if not notes_batch: break
                    
                    accepted_notes = [note for note in notes_batch if self._is_paper_accepted(note, config)]
                    
                    page_new_papers, found_hwm = [], False
                    for note in accepted_notes:
                        if note.id == hwm_id:
                            found_hwm = True; break
                        page_new_papers.append(note)
                    new_papers_found.extend(page_new_papers)
                    if found_hwm:
                        logging.info(f"Found HWM '{hwm_id}'. Stopping fetch."); break
                    offset += len(notes_batch)

                if not new_papers_found:
                    logging.info(f"No new accepted papers to process for '{config['name']}'."); return

                newest_paper_id = new_papers_found[0].id
                papers_to_commit = [p for p in [self._parse_note_to_paper(n, config) for n in new_papers_found] if p]
                
                session.add_all(papers_to_commit)
                if hwm_result:
                    hwm_result.last_processed_marker = newest_paper_id
                else:
                    session.add(JobTracker(job_name=job_name, last_processed_marker=newest_paper_id))
                await session.commit()
                logging.info(f"Successfully committed {len(papers_to_commit)} accepted papers for '{config['name']}' and set new HWM to '{newest_paper_id}'.")
            except Exception as e:
                await session.rollback()
                logging.error(f"CRITICAL: Transaction failed for '{config['name']}'. Rolling back. Error: {e}", exc_info=True)

    async def _sync_venue(self, config):
        strategy = config['sync_strategy']
        logging.info(f"--- Processing venue: {config['name']} (Strategy: {strategy.name}) ---")
        try:
            if strategy == SyncStrategy.INCREMENTAL_SYNC:
                await self._incremental_sync_journal(config)
            else:
                await self._full_sync_venue(config)
        except Exception as e:
            logging.error(f"❌ Unexpected critical error processing venue '{config['name']}': {e}", exc_info=True)

    async def run(self):
        logging.info("--- Starting OpenReview Hybrid Sync Run ---")
        venues_to_process = self._generate_full_venue_list()
        conference_configs = [v for v in venues_to_process if v['sync_strategy'] == SyncStrategy.FULL_SYNC]
        journal_configs = [v for v in venues_to_process if v['sync_strategy'] == SyncStrategy.INCREMENTAL_SYNC]
        logging.info(f"Syncing {len(conference_configs)} conferences concurrently...")
        if conference_configs:
            await asyncio.gather(*[self._sync_venue(c) for c in conference_configs])
        logging.info(f"Syncing {len(journal_configs)} journals sequentially...")
        for config in journal_configs:
            await self._sync_venue(config)
        logging.info("--- ✅ All venue syncs complete. ---")

if __name__ == "__main__":
    fetcher = OpenReviewFetcher()
    asyncio.run(fetcher.run())