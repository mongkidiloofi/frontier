# File: backend/services/ranking_updater.py

import asyncio
import logging
import math
from sqlalchemy import select, update, func, cast, Float, case
from sqlalchemy.ext.asyncio import AsyncSession

# --- Project Imports ---
from model.database import SessionMaker
from model.paper import Paper
from model.author import Author
# --- MODIFICATION: Import the new config values ---
from services.config import (
    LOGGING_CONFIG,
    RANKING_AUTHOR_WEIGHT_H_INDEX,
    RANKING_AUTHOR_WEIGHT_CITATIONS,
    RANKING_AUTHOR_WEIGHT_VENUES,
    RANKING_PAPER_WEIGHT_RECENCY,
    RANKING_PAPER_WEIGHT_REPUTATION,
    RANKING_PAPER_WEIGHT_POPULARITY,
    RANKING_PAPER_RECENCY_DECAY_CONSTANT,
)

logging.basicConfig(**LOGGING_CONFIG)


class RankingUpdater:
    """
    A standalone service to perform intensive, offline calculations for author
    reputations and paper ranking scores. This process is designed to be run

    periodically (e.g., as a nightly cron job).
    """

    async def _update_author_reputations(self, session: AsyncSession):
        """Calculates and updates reputation scores for all authors in a single bulk operation."""
        logging.info("Starting author reputation update using in-database calculation...")

        # CTE 1: Calculate the raw components for each author's score.
        # We use logarithmic scaling for citations and venues to handle their skewed distribution.
        components_cte = (
            select(
                Author.id.label("author_id"),
                cast(func.coalesce(Author.h_index, 0), Float).label("c_h_index"),
                func.log10(cast(func.coalesce(Author.cited_by_count, 0), Float) + 1.0).label("c_citations"),
                func.log(cast(func.coalesce(Author.top_tier_venue_count, 0), Float) + 1.0).label("c_venues")
            )
            .where(Author.openalex_id.isnot(None)) # Only calculate for authors with OpenAlex data.
            .cte("author_components")
        )

        # CTE 2: Use window functions to find the max value of each component across all authors.
        # This is for min-max normalization. `greatest` prevents division by zero.
        max_values_cte = (
            select(
                components_cte.c.author_id,
                components_cte.c.c_h_index,
                components_cte.c.c_citations,
                components_cte.c.c_venues,
                func.greatest(func.max(components_cte.c.c_h_index).over(), 1.0).label("max_h"),
                func.greatest(func.max(components_cte.c.c_citations).over(), 1.0).label("max_c"),
                func.greatest(func.max(components_cte.c.c_venues).over(), 1.0).label("max_v")
            ).cte("author_max_values")
        )

        # CTE 3: Calculate the final normalized score for each author using the configured weights.
        final_scores_cte = (
            select(
                max_values_cte.c.author_id,
                (
                    (RANKING_AUTHOR_WEIGHT_H_INDEX * max_values_cte.c.c_h_index / max_values_cte.c.max_h) +
                    (RANKING_AUTHOR_WEIGHT_CITATIONS * max_values_cte.c.c_citations / max_values_cte.c.max_c) +
                    (RANKING_AUTHOR_WEIGHT_VENUES * max_values_cte.c.c_venues / max_values_cte.c.max_v)
                ).label("final_score")
            ).cte("author_final_scores")
        )

        # Perform the bulk UPDATE by joining with the final scores CTE.
        update_linked_stmt = (
            update(Author)
            .where(Author.id == final_scores_cte.c.author_id)
            .values(reputation_score=final_scores_cte.c.final_score)
        )
        
        # Reset score for any authors without OpenAlex data.
        update_unlinked_stmt = (
            update(Author)
            .where(Author.openalex_id.is_(None))
            .values(reputation_score=0.0)
        )
        
        linked_result = await session.execute(update_linked_stmt)
        unlinked_result = await session.execute(update_unlinked_stmt)
        
        logging.info(
            f"Bulk updated reputation scores for {linked_result.rowcount} linked "
            f"and reset scores for {unlinked_result.rowcount} unlinked authors."
        )

    async def _update_paper_scores(self, session: AsyncSession):
        """Calculates and updates final scores for all ArXiv papers in a single bulk operation."""
        # Note: This is intentionally limited to ArXiv papers as per current strategy.
        logging.info("Starting paper final_score update for ArXiv papers only...")

        # Subquery to get the sum of author reputations for each paper.
        sum_author_rep_subquery = (
            select(
                Paper.id.label("paper_id"),
                func.coalesce(func.sum(Author.reputation_score), 0.0).label("reputation_component")
            )
            .join(Paper.authors, isouter=True)
            .where(Paper.source == 'arxiv') # Filter early for efficiency.
            .group_by(Paper.id)
            .subquery('sum_author_rep')
        )
        
        # CTE 1: Calculate the raw, un-normalized components for each paper's score.
        calculations_cte = (
            select(
                Paper.id.label("paper_id"),
                sum_author_rep_subquery.c.reputation_component,
                # Recency uses exponential decay based on the paper's age in days.
                func.exp(-RANKING_PAPER_RECENCY_DECAY_CONSTANT * (func.extract('epoch', func.now() - Paper.year_or_date) / (60*60*24))).label("recency_component"),
                
                # --- ADDED COMMENT ---
                # Popularity is calculated using the Wilson Score Confidence Interval lower bound.
                # This is a statistical method that is more robust than a simple upvote percentage,
                # especially for items with a small number of total votes.
                # It balances the proportion of positive ratings with the uncertainty of a small sample size.
                # See: https://en.wikipedia.org/wiki/Binomial_proportion_confidence_interval#Wilson_score_interval
                ((cast(Paper.upvotes, Float) / func.greatest(cast(Paper.upvotes + Paper.downvotes, Float), 1.0) + 1.96*1.96 / (2*func.greatest(cast(Paper.upvotes + Paper.downvotes, Float), 1.0)) - 1.96 * func.sqrt((cast(Paper.upvotes, Float) * cast(Paper.downvotes, Float) / func.greatest(cast(Paper.upvotes + Paper.downvotes, Float), 1.0) + 1.96*1.96 / (4*func.greatest(cast(Paper.upvotes + Paper.downvotes, Float), 1.0))) / func.greatest(cast(Paper.upvotes + Paper.downvotes, Float), 1.0))) / (1 + 1.96*1.96 / func.greatest(cast(Paper.upvotes + Paper.downvotes, Float), 1.0))).label("popularity_component")
            )
            .join(sum_author_rep_subquery, Paper.id == sum_author_rep_subquery.c.paper_id)
            .cte('calculations')
        )

        # CTE 2: Normalize all components to a 0-1 scale using min-max normalization.
        # A CASE statement is used to prevent division by zero if all values are identical.
        normalization_cte = (
            select(
                calculations_cte.c.paper_id,
                case((func.max(calculations_cte.c.recency_component).over() == func.min(calculations_cte.c.recency_component).over(), 1.0), else_=((calculations_cte.c.recency_component - func.min(calculations_cte.c.recency_component).over()) / (func.max(calculations_cte.c.recency_component).over() - func.min(calculations_cte.c.recency_component).over() + 1e-9))).label("norm_recency"),
                case((func.max(calculations_cte.c.reputation_component).over() == func.min(calculations_cte.c.reputation_component).over(), 1.0), else_=((calculations_cte.c.reputation_component - func.min(calculations_cte.c.reputation_component).over()) / (func.max(calculations_cte.c.reputation_component).over() - func.min(calculations_cte.c.reputation_component).over() + 1e-9))).label("norm_reputation"),
                case((func.max(calculations_cte.c.popularity_component).over() == func.min(calculations_cte.c.popularity_component).over(), 0.0), else_=((calculations_cte.c.popularity_component - func.min(calculations_cte.c.popularity_component).over()) / (func.max(calculations_cte.c.popularity_component).over() - func.min(calculations_cte.c.popularity_component).over() + 1e-9))).label("norm_popularity")
            ).cte('normalization')
        )
        
        # CTE 3: Calculate the final weighted score from the normalized components.
        final_scores_cte = (
            select(
                normalization_cte.c.paper_id,
                normalization_cte.c.norm_recency.label("recency_component"),
                normalization_cte.c.norm_reputation.label("reputation_component"),
                normalization_cte.c.norm_popularity.label("popularity_component"),
                ((RANKING_PAPER_WEIGHT_RECENCY * normalization_cte.c.norm_recency) +
                 (RANKING_PAPER_WEIGHT_REPUTATION * normalization_cte.c.norm_reputation) +
                 (RANKING_PAPER_WEIGHT_POPULARITY * normalization_cte.c.norm_popularity)
                ).label("final_score")
            ).cte("final_scores")
        )
        
        # Perform the final bulk UPDATE.
        stmt = (
            update(Paper)
            .where(Paper.id == final_scores_cte.c.paper_id)
            .values(
                final_score=final_scores_cte.c.final_score,
                recency_component=final_scores_cte.c.recency_component,
                reputation_component=final_scores_cte.c.reputation_component,
                popularity_component=final_scores_cte.c.popularity_component
            )
        )
        
        result = await session.execute(stmt)
        logging.info(f"Bulk updated final_score for {result.rowcount} ArXiv papers.")

    async def run(self):
        """Executes the full ranking update process within a single transaction."""
        logging.info("--- Starting Ranking Updater Run ---")
        async with SessionMaker() as session:
            try:
                await self._update_author_reputations(session)
                await self._update_paper_scores(session)
                
                await session.commit()
                logging.info("--- ✅ Ranking Updater Run Complete ---")
            except Exception as e:
                await session.rollback()
                logging.error(f"--- ❌ Ranking Updater Run Failed. Rolled back transaction. Error: {e} ---", exc_info=True)

if __name__ == "__main__":
    updater = RankingUpdater()
    asyncio.run(updater.run())