import { supabase } from '$lib/supabaseClient';
import type { Paper, PaperDTO, Comment, CommentReadDTO } from '$lib/types';

const BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

/**
 * A wrapper around the native `fetch` function that automatically:
 * 1. Prepends the API base URL.
 * 2. Gets the JWT from Supabase and adds the `Authorization` header.
 * 3. Sets default JSON headers.
 * 4. Provides consistent error handling for failed requests.
 * @param endpoint The API endpoint to call (e.g., '/api/papers').
 * @param options The standard `fetch` options object.
 * @returns A promise that resolves to the JSON response body.
 */
async function apiFetch<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
  // Get the current user session from Supabase.
  const { data: { session } } = await supabase.auth.getSession();
  
  // Create a new Headers object, preserving any headers from the original call.
  const headers = new Headers(options.headers);
  
  // Set standard headers for JSON APIs.
  headers.set('Content-Type', 'application/json');
  headers.set('Accept', 'application/json');

  // If a user is logged in, add the JWT as a Bearer token.
  if (session?.access_token) {
    headers.set('Authorization', `Bearer ${session.access_token}`);
  }

  const response = await fetch(`${BASE_URL}${endpoint}`, {
    ...options,
    headers, // Use the new, complete headers object.
  });

  // Handle non-successful responses.
  if (!response.ok) {
    const errorBody = await response.json().catch(() => ({ detail: 'An unknown error occurred' }));
    throw new Error(errorBody.detail || `API request failed: ${response.statusText}`);
  }
  
  // Handle successful 204 No Content responses by returning null.
  if (response.status === 204) {
      return null as T;
  }
  
  // For all other successful responses, parse and return the JSON body.
  return await response.json();
}

// --- DATA TRANSFORMATION ---
// These functions convert the DTOs from the API (with string dates)
// into the frontend's internal types (with Date objects).

function transformPaper(dto: PaperDTO): Paper {
  return {
    ...dto,
    year_or_date: dto.year_or_date ? new Date(dto.year_or_date) : null,
  };
}

function transformComment(dto: CommentReadDTO): Comment {
  return {
    ...dto,
    created_at: new Date(dto.created_at),
  };
}


// --- API ENDPOINT FUNCTIONS ---
// All functions below now automatically send the auth token because they use `apiFetch`.

export interface FetchPapersParams {
  source: 'arxiv' | 'openreview';
  limit?: number;
  offset?: number;
  tags?: string[];
  venue?: string;
  year?: number;
  category?: string;
}

export async function fetchPapers({
  source, limit = 20, offset = 0, tags = [], venue, year, category
}: FetchPapersParams): Promise<Paper[]> {
  const params = new URLSearchParams();
  params.set('limit', String(limit));
  params.set('offset', String(offset));
  if (tags && tags.length > 0) params.set('tags', tags.join(','));
  if (venue) params.set('venue', venue);
  if (year) params.set('year', String(year));
  if (category) params.set('category', category);

  const rawPapers = await apiFetch<PaperDTO[]>(`/api/papers/${source}?${params.toString()}`);
  return rawPapers.map(transformPaper);
}

export async function fetchPaperById(id: number): Promise<Paper> {
  const rawPaper = await apiFetch<PaperDTO>(`/api/papers/${id}`);
  return transformPaper(rawPaper);
}

export async function fetchAllTags(): Promise<string[]> {
  // Assuming the tag endpoint in your backend is /api/tags
  return apiFetch<string[]>('/api/tags/');
}

export async function voteOnPaper(paperId: number, direction: 'up' | 'down'): Promise<void> {
  await apiFetch<void>(`/api/papers/${paperId}/vote`, {
    method: 'POST',
    body: JSON.stringify({ direction }),
  });
}

export async function fetchComments(paperId: number): Promise<Comment[]> {
  const rawComments = await apiFetch<CommentReadDTO[]>(`/api/papers/${paperId}/comments`);
  return rawComments.map(transformComment);
}

export async function postComment(paperId: number, body: string): Promise<Comment> {
  const rawComment = await apiFetch<CommentReadDTO>(`/api/papers/${paperId}/comments`, {
    method: 'POST',
    body: JSON.stringify({ body }),
  });
  return transformComment(rawComment);
}

// Add other API functions like bookmarking, adding/removing tags etc. here
export async function addBookmark(paperId: number): Promise<void> {
    await apiFetch<void>(`/api/papers/${paperId}/bookmark`, {
        method: 'POST',
    });
}

export async function removeBookmark(paperId: number): Promise<void> {
    await apiFetch<void>(`/api/papers/${paperId}/bookmark`, {
        method: 'DELETE',
    });
}