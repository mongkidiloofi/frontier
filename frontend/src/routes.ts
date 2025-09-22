import Home from './pages/Home.svelte';
import { wrap } from 'svelte-spa-router/wrap';

export const routes = {
  // The Home component is loaded eagerly as it's the main entry point.
  '/': Home,
  
  // --- DYNAMIC IMPORTS FOR CODE SPLITTING ---
  // These pages will only be downloaded by the browser when the user navigates to them.

  '/paper/:id': wrap({
    asyncComponent: () => import('./pages/PaperDetail.svelte')
  }),

  // -- ADDED AUTHENTICATION ROUTES --
  '/login': wrap({
    asyncComponent: () => import('./pages/Login.svelte')
  }),

  '/register': wrap({
    asyncComponent: () => import('./pages/Register.svelte')
  }),
  
  // -- ADDED ACCOUNT PAGE ROUTE --
  // This is for the "My Account" link in the header.
  '/account': wrap({
    asyncComponent: () => import('./pages/Account.svelte')
  }),

  // -- CATCH-ALL FOR 404 --
  // This must be the last route in the list.
  '*': wrap({
    asyncComponent: () => import('./pages/NotFound.svelte')
  }),
};