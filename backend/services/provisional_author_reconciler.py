# File: backend/services/provisional_author_reconciler.py

import asyncio
import logging
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from model.database import SessionMaker
from model.paper import Paper
from model.author import Author
from services.openalex_service import openalex_service
from services.config import LOGGING_CONFIG

logging.basicConfig(**LOGGING_CONFIG)
RECONCILIATION_BATCH_SIZE = 25

class ProvisionalAuthorReconciler:
    """
    Periodically checks for papers with provisional authors and attempts to
    reconcile them against OpenAlex by matching on title and author lists.
    """

    async def _find_papers_with_provisional_authors(self, session: AsyncSession) -> list[Paper]:
        """Finds a batch of distinct papers that are linked to at least one provisional author."""
        stmt = (
            select(Paper)
            .join(Paper.authors)
            .where(Author.is_provisional == True)
            .options(selectinload(Paper.authors))
            .distinct()
            .limit(RECONCILIATION_BATCH_SIZE)
        )
        return (await session.execute(stmt)).scalars().all()

    async def _get_ground_truth_for_paper(self, paper: Paper) -> list[dict] | None:
        """
        Fetches the canonical list of authors for a paper from OpenAlex by
        searching for its title and finding the best author-list match.
        """
        openalex_works = await openalex_service.get_works_by_title(paper.title)
        if not openalex_works:
            logging.warning(f"Could not find any work in OpenAlex with title similar to '{paper.title}'.")
            return None

        local_author_names = {author.display_name.lower() for author in paper.authors}
        best_match = None
        max_score = -1

        for work in openalex_works:
            authorships = work.get('authorships', [])
            if not authorships:
                continue

            openalex_author_names = {auth.get('author', {}).get('display_name', '').lower() for auth in authorships}
            score = len(local_author_names.intersection(openalex_author_names))
            
            if score > max_score:
                max_score = score
                best_match = work

        if best_match and max_score > 0:
            logging.info(f"Found best match for paper '{paper.title}' with an author overlap score of {max_score}.")
            return [
                {'display_name': auth.get('author', {}).get('display_name'), 'id': auth.get('author', {}).get('id')}
                for auth in best_match.get('authorships', [])
                if auth.get('author', {}).get('display_name') and auth.get('author', {}).get('id')
            ]
        
        logging.warning(f"Found {len(openalex_works)} matches for title '{paper.title}', but none had sufficient author overlap.")
        return None

    async def run(self):
        """Main execution method for the reconciliation job."""
        logging.info("--- Starting Provisional Author Reconciler Run ---")
        async with SessionMaker() as session:
            try:
                papers_to_reconcile = await self._find_papers_with_provisional_authors(session)
                if not papers_to_reconcile:
                    logging.info("No papers with provisional authors found to reconcile."); return

                logging.info(f"Found {len(papers_to_reconcile)} papers to reconcile.")
                
                reconciliation_context = {
                    'promoted_provisional_ids': set(),
                    'merged_provisional_ids': set(),
                    'newly_confirmed_authors': {} # Maps openalex_id -> Author object
                }
                
                for paper in papers_to_reconcile:
                    await self._reconcile_one_paper(session, paper, reconciliation_context)

                orphaned_ids = reconciliation_context['merged_provisional_ids']
                if orphaned_ids:
                    logging.info(f"Cleaning up {len(orphaned_ids)} now-orphaned provisional authors...")
                    await session.execute(delete(Author).where(Author.id.in_(orphaned_ids)))

                await session.commit()
                logging.info("--- ✅ Provisional Author Reconciler Run Complete ---")

            except Exception as e:
                await session.rollback()
                logging.error(f"--- ❌ Reconciler Run Failed. Rolled back transaction. Error: {e} ---", exc_info=True)

    async def _reconcile_one_paper(self, session: AsyncSession, paper: Paper, context: dict):
        """Applies the promote-or-merge logic for a single paper."""
        logging.info(f"Reconciling paper ID {paper.id} ({paper.source_id})")
        
        ground_truth_authors = await self._get_ground_truth_for_paper(paper)
        if not ground_truth_authors:
            logging.warning(f"Could not get ground truth for paper {paper.id}. Skipping."); return

        provisional_in_paper = [author for author in paper.authors if author.is_provisional]
        
        gt_openalex_ids = {auth['id'].split('/')[-1] for auth in ground_truth_authors if auth['id']}
        existing_confirmed_authors = {
            author.openalex_id: author for author in
            (await session.execute(select(Author).where(Author.openalex_id.in_(gt_openalex_ids)))).scalars().all()
        }

        for prov_author in provisional_in_paper:
            gt_author_data = next((gt for gt in ground_truth_authors if gt['display_name'] == prov_author.display_name), None)
            if not gt_author_data or not gt_author_data.get('id'):
                logging.warning(f"Provisional author '{prov_author.display_name}' not in ground truth for paper {paper.id}."); continue
            
            correct_openalex_id = gt_author_data['id'].split('/')[-1]

            confirmed_author = existing_confirmed_authors.get(correct_openalex_id) or context['newly_confirmed_authors'].get(correct_openalex_id)
            if confirmed_author:
                if confirmed_author not in paper.authors: paper.authors.append(confirmed_author)
                if prov_author in paper.authors: paper.authors.remove(prov_author)
                context['merged_provisional_ids'].add(prov_author.id)
                logging.info(f"MERGED: '{prov_author.display_name}' into existing author {confirmed_author.openalex_id}")
            elif prov_author.id not in context['promoted_provisional_ids'] and prov_author.id not in context['merged_provisional_ids']:
                logging.info(f"PROMOTING: '{prov_author.display_name}' to new confirmed author {correct_openalex_id}")
                prov_author.openalex_id = correct_openalex_id
                prov_author.is_provisional = False
                
                # Backfill the author stats from OpenAlex
                full_author_data = await openalex_service._create_author_from_api_data(prov_author.display_name)
                prov_author.h_index = full_author_data.h_index
                prov_author.cited_by_count = full_author_data.cited_by_count
                if not full_author_data.is_provisional:
                   prov_author.top_tier_venue_count = await openalex_service._calculate_top_tier_venue_count(full_author_data.openalex_id)

                context['promoted_provisional_ids'].add(prov_author.id)
                context['newly_confirmed_authors'][correct_openalex_id] = prov_author

if __name__ == "__main__":
    reconciler = ProvisionalAuthorReconciler()
    asyncio.run(reconciler.run())