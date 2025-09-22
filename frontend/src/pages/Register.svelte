<script lang="ts">
  import { supabase } from '$lib/supabaseClient';

  let email = '';
  let password = '';
  let loading = false;
  let error: string | null = null;
  let message: string | null = null;

  const handleRegister = async () => {
    loading = true;
    error = null;
    message = null;
    try {
      const { error: authError } = await supabase.auth.signUp({
        email,
        password,
      });
      if (authError) throw authError;
      message = 'Registration successful! Please check your email to confirm your account.';
    } catch (e: any) {
      error = e.message;
    } finally {
      loading = false;
    }
  };
</script>

<div class="auth-container">
  <h2>Register</h2>
  <p>Create a new account.</p>
  <form on:submit|preventDefault={handleRegister}>
    <div class="form-group">
      <label for="email">Email</label>
      <input id="email" type="email" bind:value={email} required />
    </div>
    <div class="form-group">
      <label for="password">Password</label>
      <input id="password" type="password" bind:value={password} required minlength="6" />
    </div>
    <button type="submit" disabled={loading}>
      {loading ? 'Registering...' : 'Register'}
    </button>
    {#if error}
      <p class="error">{error}</p>
    {/if}
    {#if message}
        <p class="success">{message}</p>
    {/if}
  </form>
  <p>Already have an account? <a href="/#/login">Login</a></p>
</div>

<style>
  /* You can share styles with Login.svelte or keep them separate */
  .auth-container { max-width: 400px; margin: 4rem auto; padding: 2rem; border: 1px solid #ccc; border-radius: 8px; }
  .form-group { margin-bottom: 1rem; }
  label { display: block; margin-bottom: 0.5rem; }
  input { width: 100%; padding: 0.5rem; }
  button { width: 100%; padding: 0.75rem; background-color: #333; color: white; border: none; cursor: pointer; }
  button:disabled { background-color: #888; }
  .error { color: red; margin-top: 1rem; }
  .success { color: green; margin-top: 1rem; }
</style>