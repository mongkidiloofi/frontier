<script lang="ts">
  import { onMount } from 'svelte';
  import { auth } from '$lib/stores/auth';
  import { push } from 'svelte-spa-router';

  // This reactive statement will automatically redirect if the user logs out
  // while on this page.
  $: if (!$auth.loading && !$auth.user) {
    push('/login');
  }

  // This check runs when the component first loads.
  onMount(() => {
    if (!$auth.loading && !$auth.user) {
      push('/login');
    }
  });
</script>

<div class="account-container">
  {#if $auth.loading}
    <p>Loading account details...</p>
  {:else if $auth.user}
    <h2>My Account</h2>
    <p>Welcome back!</p>
    
    <div class="user-details">
      <p><strong>User ID:</strong> {$auth.user.id}</p>
      <p><strong>Email:</strong> {$auth.user.email}</p>

      <!-- FIX: Wrap the 'Last Sign In' display in an #if block -->
      <!-- This ensures we only try to format the date if it actually exists. -->
      {#if $auth.user.last_sign_in_at}
        <p><strong>Last Sign In:</strong> {new Date($auth.user.last_sign_in_at).toLocaleString()}</p>
      {/if}
      
    </div>

    <!-- You can add more account management features here -->

  {:else}
    <!-- This content will be briefly visible before the redirect happens -->
    <p>Redirecting to login...</p>
  {/if}
</div>

<style>
  .account-container {
    max-width: 800px;
    margin: 2rem auto;
    padding: 2rem;
  }
  .user-details {
    margin-top: 1.5rem;
    padding: 1.5rem;
    background-color: #f9f9f9;
    border-radius: 8px;
    border: 1px solid #eee;
  }
  .user-details p {
    margin: 0.5rem 0;
  }
</style>