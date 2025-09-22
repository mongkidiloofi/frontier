import { writable } from 'svelte/store';

export type Source = 'arxiv' | 'openreview';

// Type definitions remain the same - they are perfect.
interface ArxivFilters {
  tags: string[];
}

interface OpenReviewFilters {
  tags: string[];
  venue: string | null;
  year: number | null;
  category: string | null;
}

interface FeedState {
  activeSource: Source;
  filters: {
    arxiv: ArxivFilters;
    openreview: OpenReviewFilters;
  };
}

const initialState: FeedState = {
  activeSource: 'arxiv',
  filters: {
    arxiv: {
      tags: [],
    },
    openreview: {
      tags: [],
      venue: null,
      year: null,
      category: null,
    },
  },
};

function createFeedStore() {
  const { subscribe, set, update } = writable<FeedState>(initialState);

  return {
    subscribe,

    // This method is correct. It returns a new top-level state object.
    setSource: (source: Source) => update(s => ({ ...s, activeSource: source })),
    
    // --- FIX: Updated to be fully immutable ---
    // We now return a new state object, ensuring Svelte's reactivity triggers correctly.
    addTag: (tag: string) => update(state => {
      const activeFilters = state.filters[state.activeSource];
      if (!tag || activeFilters.tags.includes(tag)) {
        return state; // No change, return the original state
      }

      const newTags = [...activeFilters.tags, tag];

      return {
        ...state,
        filters: {
          ...state.filters,
          [state.activeSource]: {
            ...activeFilters,
            tags: newTags,
          },
        },
      };
    }),

    // --- FIX: Updated to be fully immutable ---
    removeTag: (tagToRemove: string) => update(state => {
      const activeFilters = state.filters[state.activeSource];
      const newTags = activeFilters.tags.filter(t => t !== tagToRemove);

      // Avoid creating new objects if nothing changed
      if (newTags.length === activeFilters.tags.length) {
        return state;
      }

      return {
        ...state,
        filters: {
          ...state.filters,
          [state.activeSource]: {
            ...activeFilters,
            tags: newTags,
          },
        },
      };
    }),

    // --- FIX: OpenReview setters are now fully immutable ---
    setVenue: (venue: string | null) => update(state => ({
      ...state,
      filters: {
        ...state.filters,
        openreview: { ...state.filters.openreview, venue: venue },
      },
    })),

    setYear: (year: number | null) => update(state => ({
      ...state,
      filters: {
        ...state.filters,
        openreview: { ...state.filters.openreview, year: year },
      },
    })),

    setCategory: (category: string | null) => update(state => ({
      ...state,
      filters: {
        ...state.filters,
        openreview: { ...state.filters.openreview, category: category },
      },
    })),
    
    // It's good practice to have a reset function
    reset: () => set(initialState),
  };
}

export const feed = createFeedStore();