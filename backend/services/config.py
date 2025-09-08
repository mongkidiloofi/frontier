# File: services/config.py
"""
Centralized configuration for all data fetching and processing services.
This file defines constants, API settings, and structured configurations
to ensure consistency and ease of maintenance across the application.
"""

import logging
from dataclasses import dataclass
from enum import Enum, auto
from typing import Optional
import re

# ==============================================================================
# --- Service-Wide Configuration ---
# ==============================================================================

# The number of papers to process in a batch before committing to the database.
DB_COMMIT_BATCH_SIZE = 20

# The number of months a paper should be kept before being considered for pruning.
PAPER_SHELF_LIFE_MONTHS = 6

# Standard logging configuration for all services.
# A level of INFO is recommended for production to avoid excessive noise.
LOGGING_CONFIG = {
    "level": logging.INFO,
    "format": "%(asctime)s - %(levelname)s - [%(filename)s:%(lineno)d] - %(message)s",
}


# ==============================================================================
# --- Enums and Dataclasses for Structured Configuration ---
# ==============================================================================
# Using enums and dataclasses prevents errors from typos in string-based configs
# and provides better autocompletion and static analysis.

class VenueType(Enum):
    """Defines the type of a venue (e.g., conference vs. journal)."""
    CONFERENCE = auto()
    JOURNAL = auto()

class CategoryLogic(Enum):
    """Defines how to determine a paper's category for a given venue."""
    PARSE_FROM_VENUE_STRING = auto()  # e.g., "ICLR 2024 Workshop" -> "Workshop"
    PARSE_FROM_DIRECT_FIELD = auto()  # e.g., from a field like 'certifications'

class SyncStrategy(Enum):
    """Defines the sync strategy for a venue in OpenReview."""
    FULL_SYNC = auto()          # Always fetches all papers for the venue.
    INCREMENTAL_SYNC = auto()   # Uses a high-water mark to fetch only new papers.

@dataclass
class VenueConfig:
    """A structured configuration for an OpenReview venue."""
    name_prefix: str
    display_name: str
    venueid_pattern: str
    type: VenueType
    start_year: Optional[int] = None
    category_logic: Optional[CategoryLogic] = None
    category_field_name: Optional[str] = None
    sync_strategy: SyncStrategy = SyncStrategy.FULL_SYNC


# ==============================================================================
# --- ArXiv Fetcher Configuration ---
# ==============================================================================

ARXIV_FETCHER_JOB_NAME = "arxiv_stack_pointer_fetcher"
ARXIV_CATEGORIES = [
    "cs.AI", "cs.CL", "cs.CV", "cs.LG", "cs.MA", "cs.RO",
    "math.OC", "eess.SY", "q-bio.NC", "stat.ML"
]
ARXIV_API_PAGE_SIZE = 200
ARXIV_MAX_FETCH_SIZE = 2000  # Max papers in one API call. MUST be <= 2000.
ARXIV_MAX_FETCH_ATTEMPTS = 5 # For exponential search to find HWM.
ARXIV_API_DELAY_SECONDS = 3.0  # Politeness delay between paged requests.


# ==============================================================================
# --- OpenReview Fetcher Configuration ---
# ==============================================================================

OPENREVIEW_API_PAGE_SIZE = 1000
OPENREVIEW_MAX_FETCH_ATTEMPTS = 5  # For exponential search.

# A list of structured configurations for each venue to be fetched from OpenReview.
OPENREVIEW_VENUE_CONFIGS: list[VenueConfig] = [
    VenueConfig(name_prefix='ICLR.cc', display_name='ICLR', venueid_pattern='{base}/{year}/Conference', start_year=2024, type=VenueType.CONFERENCE, category_logic=CategoryLogic.PARSE_FROM_VENUE_STRING),
    VenueConfig(name_prefix='NeurIPS.cc', display_name='NeurIPS', venueid_pattern='{base}/{year}/Conference', start_year=2024, type=VenueType.CONFERENCE, category_logic=CategoryLogic.PARSE_FROM_VENUE_STRING),
    VenueConfig(name_prefix='ICML.cc', display_name='ICML', venueid_pattern='ICML.cc/{year}/Conference', start_year=2024, type=VenueType.CONFERENCE, category_logic=CategoryLogic.PARSE_FROM_VENUE_STRING),
    VenueConfig(name_prefix='rl-conference.cc/RLC', display_name='RLC', venueid_pattern='{base}/{year}/Conference', start_year=2024, type=VenueType.CONFERENCE),
    VenueConfig(name_prefix='robot-learning.org/CoRL', display_name='CoRL', venueid_pattern='{base}/{year}/Conference', start_year=2024, type=VenueType.CONFERENCE),
    VenueConfig(name_prefix='aistats.org/AISTATS', display_name='AISTATS', venueid_pattern='{base}/{year}/Conference', start_year=2024, type=VenueType.CONFERENCE, category_logic=CategoryLogic.PARSE_FROM_VENUE_STRING),
    VenueConfig(name_prefix='TMLR', display_name='TMLR', venueid_pattern='TMLR', type=VenueType.JOURNAL, category_logic=CategoryLogic.PARSE_FROM_DIRECT_FIELD, category_field_name='certifications', sync_strategy=SyncStrategy.INCREMENTAL_SYNC),
    VenueConfig(name_prefix='DMLR', display_name='DMLR', venueid_pattern='DMLR', type=VenueType.JOURNAL, category_logic=CategoryLogic.PARSE_FROM_DIRECT_FIELD, category_field_name='certifications', sync_strategy=SyncStrategy.INCREMENTAL_SYNC)
]


# ==============================================================================
# --- Venue Data (used by OpenAlexService and other matching logic) ---
# ==============================================================================

# A mapping from a canonical venue name to a set of its UNIQUE, SPECIFIC variations.
# Generic terms that can cause false positives have been removed or made more specific.
TOP_TIER_VENUES = {
    # General AI & Machine Learning
    "NeurIPS": {"neurips", "nips", "neural information processing systems", "advances in neural information processing systems"},
    "ICML": {"icml", "international conference on machine learning"},
    "ICLR": {"iclr", "international conference on learning representations"},
    "AISTATS": {"aistats", "artificial intelligence and statistics"},
    "UAI": {"uai", "conference on uncertainty in artificial intelligence"},
    "COLT": {"colt", "conference on learning theory"},
    "AAAI": {"aaai", "conference on artificial intelligence"},
    "IJCAI": {"ijcai", "international joint conference on artificial intelligence"},
    "RLC": {"rlc", "reinforcement learning conference"},
    "JMLR": {"jmlr", "journal of machine learning research"},
    "TMLR": {"tmlr", "transactions on machine learning research"},
    # Computer Vision
    "CVPR": {"cvpr", "conference on computer vision and pattern recognition"},
    "ICCV": {"iccv", "international conference on computer vision"},
    "ECCV": {"eccv", "european conference on computer vision"},
    "WACV": {"wacv", "winter conference on applications of computer vision"},
    "PAMI": {"pami", "ieee transactions on pattern analysis and machine intelligence"},
    # Natural Language Processing
    "ACL": {"acl", "association for computational linguistics"},
    "EMNLP": {"emnlp", "empirical methods in natural language processing"},
    "NAACL": {"naacl", "north american chapter of the association for computational linguistics"},
    "TACL": {"tacl", "transactions of the association for computational linguistics"},
    # Robotics
    "ICRA": {"icra", "international conference on robotics and automation"},
    "IROS": {"iros", "intelligent robots and systems"},
    "CoRL": {"corl", "conference on robot learning"},
    "RSS": {"rss", "robotics: science and systems"},
    # Data Mining & Information Retrieval
    "KDD": {"kdd", "conference on knowledge discovery and data mining"},
    "SIGIR": {"sigir", "conference on research and development in information retrieval"},
    "TheWebConf": {"www", "the web conference"},
    # Top-Tier General Science Journals (Made safer to prevent false positives)
    "Nature": {"nature"}, # "nature" is a less common substring than "science"
    "Science": {"science journal", "science magazine"}, # Avoids matching "computer science"
    "PNAS": {"pnas", "proceedings of the national academy of sciences"},
}

# A flattened set of all possible top-tier venue name variations for efficient lookups.
ALL_VENUE_VARIATIONS = {variation for variations in TOP_TIER_VENUES.values() for variation in variations}
VENUE_REGEX = re.compile("|".join(re.escape(v) for v in ALL_VENUE_VARIATIONS), re.IGNORECASE)

# ==============================================================================
# --- Ranking Algorithm Configuration ---
# ==============================================================================

# --- MODIFICATION: Added 'RANKING_' prefix for consistency and clarity ---

# Author Reputation Weights (should sum to 1.0)
RANKING_AUTHOR_WEIGHT_H_INDEX = 0.4
RANKING_AUTHOR_WEIGHT_CITATIONS = 0.3
RANKING_AUTHOR_WEIGHT_VENUES = 0.3

# Paper Final Score Weights (should sum to 1.0)
RANKING_PAPER_WEIGHT_RECENCY = 0.3
RANKING_PAPER_WEIGHT_REPUTATION = 0.4
RANKING_PAPER_WEIGHT_POPULARITY = 0.3

# Recency Decay Parameter
RANKING_PAPER_RECENCY_DECAY_CONSTANT = 0.1