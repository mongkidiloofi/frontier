# File: services/arxiv_fetcher.py

# In the ArxivFetcher class, above the run() method:

# TODO (Sprint Y): Refactor for architectural consistency and testability.
# Currently, this service's `run` method creates a DB session to read the HWM, and the
# `_process_and_commit_papers` method creates a separate session to write the data.
# A future architectural improvement would be to create a single session in `run()`
# and pass it down as an argument to the other methods that need it.
#
# This would provide several benefits:
# 1. Unit of Work: The entire fetcher run would become a single, atomic transaction.
# 2. Testability: Methods like `_process_and_commit_papers` could be unit tested
#    by passing in a mock session.
# 3. Dependency Contract: It would make the relationship with `openalex_service`
#    more explicit. The `openalex_service` would be required to use the session
#    passed to it, adding objects to the transaction without committing it.
#
# For now, the current implementation is stable and transactionally safe on its own.

import asyncio
import httpx
import logging
from lxml import etree
from urllib.parse import urlencode
from datetime import datetime
from dataclasses import dataclass, field
from sqlalchemy.ext.asyncio import AsyncSession

from model.database import SessionMaker
from model.paper import Paper
from model.job_tracker import JobTracker
from services.config import (
    ARXIV_CATEGORIES,
    ARXIV_FETCHER_JOB_NAME,
    LOGGING_CONFIG,
    ARXIV_API_PAGE_SIZE,
    ARXIV_API_DELAY_SECONDS,
)
from services.openalex_service import openalex_service

# Apply centralized logging configuration
logging.basicConfig(**LOGGING_CONFIG)

ARXIV_API_BASE_URL = "http://export.arxiv.org/api/query?"
# --- MODIFIED: Define separate fetch sizes for initial and subsequent runs ---
INITIAL_FETCH_SIZE = 50
SUBSEQUENT_FETCH_SIZE = 1000
# --- END MODIFICATION ---

@dataclass
class ArxivResult:
    entry_id: str
    title: str
    summary: str
    published: datetime
    authors: list[str] = field(default_factory=list)
    categories: list[str] = field(default_factory=list)
    pdf_url: str | None = None

class ArxivFetcher:
    SOURCE_NAME = 'arxiv'

    def __init__(self):
        self.client: httpx.AsyncClient | None = None
        self.job_name = ARXIV_FETCHER_JOB_NAME
        if not ARXIV_CATEGORIES:
            raise ValueError("ARXIV_CATEGORIES in config must not be empty.")
        logging.info(f"ArxivFetcher initialized for job: '{self.job_name}'")

    def _parse_feed_entry(self, entry: etree._Element) -> ArxivResult | None:
        entry_id = None
        try:
            ns = {'atom': 'http://www.w3.org/2005/Atom'}
            entry_id_elem = entry.find('atom:id', ns)
            if entry_id_elem is None or not entry_id_elem.text: return None
            entry_id = entry_id_elem.text.split('/')[-1]
            authors = [elem.text.strip() for elem in entry.findall('atom:author/atom:name', ns) if elem.text]
            if not authors: return None
            title_elem = entry.find('atom:title', ns)
            if title_elem is None or not title_elem.text: return None
            title = title_elem.text.strip().replace('\n', ' ').replace('  ', ' ')
            summary_elem = entry.find('atom:summary', ns)
            summary = summary_elem.text.strip().replace('\n', ' ') if summary_elem is not None and summary_elem.text else ""
            published_elem = entry.find('atom:published', ns)
            if published_elem is None or not published_elem.text: return None
            published_dt = datetime.strptime(published_elem.text, '%Y-%m-%dT%H:%M:%SZ')
            pdf_url = next((link.get('href') for link in entry.findall('atom:link', ns) if link.get('title') == 'pdf'), None)
            categories = [cat.get('term') for cat in entry.findall('atom:category', ns) if cat.get('term')]
            return ArxivResult(entry_id=entry_id, title=title, summary=summary, authors=authors, published=published_dt, pdf_url=pdf_url, categories=categories)
        except Exception as e:
            logging.error(f"Failed to parse entry {entry_id or 'unknown'}. Error: {e}", exc_info=True)
            return None

    async def _fetch_and_parse_page(self, url: str) -> list[etree._Element]:
        if not self.client: raise RuntimeError("HTTP client is not initialized.")
        try:
            response = await self.client.get(url, follow_redirects=True)
            response.raise_for_status()
            parser = etree.XMLParser(recover=True)
            root = etree.fromstring(response.content, parser=parser)
            ns = {'atom': 'http://www.w3.org/2005/Atom'}
            entries = root.findall('atom:entry', ns)
            logging.debug(f"Fetched {len(entries)} entries from {url}")
            return entries
        except httpx.HTTPStatusError as e:
            logging.error(f"HTTP status error fetching feed from {url} (status {e.response.status_code}): {e}", exc_info=True)
            return []
        except Exception as e:
            logging.error(f"Failed to fetch or parse feed from {url}. Error: {e}", exc_info=True)
            return []

    # --- METHOD MODIFIED TO HANDLE DYNAMIC FETCH SIZES ---
    async def _fetch_new_papers(self, search_query: str, hwm_id: str | None) -> list[ArxivResult]:
        # Determine the target size based on whether this is an initial or subsequent fetch
        target_size = SUBSEQUENT_FETCH_SIZE if hwm_id else INITIAL_FETCH_SIZE
        logging.info(f"Targeting up to {target_size} new papers for this run (HWM {'found' if hwm_id else 'not found'}).")
        
        new_papers = []
        start = 0
        # Use the dynamically determined target_size
        while len(new_papers) < target_size:
            params = {'search_query': search_query, 'start': start, 'max_results': ARXIV_API_PAGE_SIZE, 'sortBy': 'submittedDate', 'sortOrder': 'descending'}
            url = ARXIV_API_BASE_URL + urlencode(params)
            entries = await self._fetch_and_parse_page(url)
            if not entries: break
            page_is_done = False
            for entry in entries:
                parsed_paper = self._parse_feed_entry(entry)
                if parsed_paper:
                    if parsed_paper.entry_id == hwm_id:
                        logging.info(f"Reached high-water mark ID ({hwm_id}). Stopping fetch.")
                        page_is_done = True
                        break
                    new_papers.append(parsed_paper)
            if page_is_done: break
            if len(entries) < ARXIV_API_PAGE_SIZE: break
            start += ARXIV_API_PAGE_SIZE
            await asyncio.sleep(ARXIV_API_DELAY_SECONDS)
            
        # Ensure we don't return more than the target size
        return new_papers[:target_size]
    # --- END OF METHOD MODIFICATION ---

    async def _process_and_commit_papers(self, papers_to_process: list[ArxivResult]):
        if not papers_to_process:
            logging.info("No new papers to process.")
            return

        new_hwm = papers_to_process[0].entry_id
        logging.info(f"Processing {len(papers_to_process)} papers. New HWM will be {new_hwm}.")

        async with SessionMaker() as session:
            try:
                # --- REFINED LOGIC ---
                for result in papers_to_process:
                    author_models = await openalex_service.get_or_create_author_models(session, result.authors)
                    
                    primary_category = result.categories[0] if result.categories else 'cs.LG'
                    
                    # 1. Create the Paper instance
                    paper = Paper(
                        source=self.SOURCE_NAME,
                        source_id=result.entry_id,
                        title=result.title,
                        abstract=result.summary,
                        paper_url=f"https://arxiv.org/abs/{result.entry_id}",
                        pdf_url=result.pdf_url,
                        year_or_date=result.published.date(),
                        category=primary_category,
                        venue_or_category=primary_category,
                        keywords=result.categories,
                        authors_json=[{'name': name} for name in result.authors]
                    )
                    
                    # 2. Add the paper to the session immediately
                    session.add(paper)
                    
                    # 3. Assign the authors. Now both paper and authors are in the session.
                    paper.authors = author_models
                # --- END OF REFINED LOGIC ---

                logging.info(f"Added {len(papers_to_process)} new papers and their authors to the session.")
                
                job_marker = await session.get(JobTracker, self.job_name)
                if job_marker:
                    job_marker.last_processed_marker = new_hwm
                else:
                    session.add(JobTracker(job_name=self.job_name, last_processed_marker=new_hwm))
                logging.info(f"HWM for job '{self.job_name}' will be updated to {new_hwm}.")
                
                await session.commit()
                logging.info(f"SUCCESS: Committed {len(papers_to_process)} papers and updated HWM to {new_hwm}.")

            except Exception as e:
                await session.rollback()
                logging.critical(f"CRITICAL: Transaction failed. Rolling back all changes for this run. Error: {e}", exc_info=True)
                raise

    async def run(self):
        logging.info("--- Starting ArXiv Fetcher Run ---")
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                self.client = client
                async with SessionMaker() as session:
                    hwm_result = await session.get(JobTracker, self.job_name)
                    hwm = hwm_result.last_processed_marker if hwm_result else None
                logging.info(f"Current high-water mark is: {hwm}")
                query = " OR ".join([f"cat:{cat}" for cat in ARXIV_CATEGORIES])
                new_papers = await self._fetch_new_papers(query, hwm)
                await self._process_and_commit_papers(new_papers)
        except Exception as e:
            logging.critical(f"Fetcher run failed with an unhandled exception: {e}", exc_info=True)
        finally:
            if hasattr(openalex_service, 'client') and not openalex_service.client.is_closed:
                await openalex_service.client.aclose()
                logging.info("Closed OpenAlex service client.")
            logging.info("--- ArXiv Fetcher Run Complete ---")

if __name__ == "__main__":
    fetcher = ArxivFetcher()
    asyncio.run(fetcher.run())