# File: backend/services/prune_old_papers.py

import asyncio
import logging
from datetime import date
from dateutil.relativedelta import relativedelta
from sqlalchemy import delete, select

from model.database import SessionMaker
from model.paper import Paper
from services.config import PAPER_SHELF_LIFE_MONTHS, LOGGING_CONFIG

logging.basicConfig(**LOGGING_CONFIG)

PRUNE_BATCH_SIZE = 5000

class PaperPruner:
    """
    A service to periodically prune old ArXiv papers from the database.
    This helps manage database size by treating the ArXiv feed as a rolling
    window of recent content, while preserving OpenReview papers as a
    permanent archive.
    """
    
    async def run(self):
        """
        Deletes ArXiv papers older than the configured shelf life in safe,
        transactional batches to avoid long table locks on a live database.
        """
        logging.info("--- Starting ArXiv Paper Pruning Run ---")

        cutoff_date = date.today() - relativedelta(months=PAPER_SHELF_LIFE_MONTHS)
        logging.info(f"Calculated cutoff date: ArXiv papers before {cutoff_date} will be pruned.")
        
        total_deleted_count = 0
        
        while True:
            deleted_in_batch = await self._prune_batch(cutoff_date)
            total_deleted_count += deleted_in_batch
            
            # If the last batch was smaller than the max size, we're done.
            if deleted_in_batch < PRUNE_BATCH_SIZE:
                break
            
            logging.info(f"Processed a full batch of {deleted_in_batch}. Checking for more...")
            await asyncio.sleep(1) # Yield to event loop between large batches.

        logging.info(f"✅ Pruning complete. Total old ArXiv papers deleted: {total_deleted_count}.")

    async def _prune_batch(self, cutoff_date: date) -> int:
        """Deletes a single batch of old papers and returns the number of deleted rows."""
        async with SessionMaker() as session:
            try:
                # This subquery efficiently finds the primary keys of the rows to delete.
                target_ids_subquery = (
                    select(Paper.id)
                    .where(Paper.source == 'arxiv')
                    .where(Paper.year_or_date < cutoff_date)
                    .limit(PRUNE_BATCH_SIZE)
                    .scalar_subquery()
                )
                
                delete_stmt = (
                    delete(Paper)
                    .where(Paper.id.in_(target_ids_subquery))
                    .returning(Paper.id) # Use returning to get an accurate count
                )
                
                result = await session.execute(delete_stmt)
                await session.commit()

                rowcount = len(result.all()) # More reliable way to get count from `returning`
                if rowcount > 0:
                    logging.info(f"Pruned batch of {rowcount} papers.")
                return rowcount

            except Exception as e:
                await session.rollback()
                logging.error(f"❌ A pruning batch failed. Rolled back. Error: {e}", exc_info=True)
                # Re-raise to stop the entire run if a batch fails, which is safer.
                raise

if __name__ == "__main__":
    pruner = PaperPruner()
    asyncio.run(pruner.run())