<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { auth } from '$lib/stores/authStore.svelte';
	import Logo from '$lib/components/Logo.svelte';
	import { Lock, Mail, Eye, EyeOff, ArrowRight, AlertCircle, ShieldCheck, Sparkles } from 'lucide-svelte';

	let email = $state('');
	let password = $state('');
	let rememberMe = $state(true);
	let showPassword = $state(false);
	let isSubmitting = $state(false);
	let errorMessage = $state<string | null>(null);

	// Validate target redirect to prevent open redirect attacks
	function getSafeRedirect(): string {
		const target = page.url.searchParams.get('redirect');
		if (target && target.startsWith('/') && !target.startsWith('//') && !target.includes('\\')) {
			return target;
		}
		return '/editor';
	}

	async function handleSubmit(e: SubmitEvent) {
		e.preventDefault();
		errorMessage = null;

		const cleanEmail = email.trim();
		if (!cleanEmail) {
			errorMessage = 'Please provide your studio account email.';
			return;
		}
		if (!password) {
			errorMessage = 'Please enter your password.';
			return;
		}

		isSubmitting = true;
		try {
			await auth.login({
				email: cleanEmail,
				password,
				remember_me: rememberMe
			});
			const dest = getSafeRedirect();
			goto(dest);
		} catch (err: any) {
			errorMessage = err?.message || 'Authentication failed. Please verify credentials.';
		} finally {
			isSubmitting = false;
		}
	}
</script>

<svelte:head>
	<title>Sign In — FRAMORA Creative Studio</title>
	<meta name="description" content="Sign in to your FRAMORA AI video editing workspace." />
</svelte:head>

<div class="auth-viewport">
	<!-- Background Ambient Accents -->
	<div class="ambient-glow"></div>
	<div class="grid-overlay"></div>

	<div class="auth-container">
		<!-- Header / Identity Node -->
		<header class="auth-header">
			<a href="/" class="brand-anchor" aria-label="FRAMORA Home">
				<Logo size="md" interactive={true} />
			</a>
			<div class="node-tag">
				<span class="pulse-indicator"></span>
				<span class="mono-label">SECURE // IDENTITY NODE</span>
			</div>
		</header>

		<!-- Main Auth Card -->
		<div class="auth-card">
			<div class="card-accent-bar"></div>

			<div class="card-body">
				<div class="title-block">
					<h1 class="auth-title">STUDIO ACCESS</h1>
					<p class="auth-subtitle">Enter credentials to open your timeline and render engines.</p>
				</div>

				{#if errorMessage}
					<div class="error-banner" role="alert">
						<AlertCircle size={16} class="error-icon" />
						<span class="error-text">{errorMessage}</span>
					</div>
				{/if}

				<form onsubmit={handleSubmit} class="auth-form" novalidate>
					<!-- Email Field -->
					<div class="form-group">
						<div class="label-row">
							<label for="email" class="field-label">EMAIL ADDRESS</label>
							<span class="field-spec">RFC 5322</span>
						</div>
						<div class="input-wrapper">
							<span class="input-icon">
								<Mail size={16} />
							</span>
							<input
								id="email"
								type="email"
								bind:value={email}
								placeholder="creator@studio.com"
								required
								autocomplete="email"
								class="auth-input"
								disabled={isSubmitting}
							/>
						</div>
					</div>

					<!-- Password Field -->
					<div class="form-group">
						<div class="label-row">
							<label for="password" class="field-label">PASSWORD</label>
							<a href="/forgot-password" class="forgot-link">Forgot password?</a>
						</div>
						<div class="input-wrapper">
							<span class="input-icon">
								<Lock size={16} />
							</span>
							<input
								id="password"
								type={showPassword ? 'text' : 'password'}
								bind:value={password}
								placeholder="••••••••••••"
								required
								autocomplete="current-password"
								class="auth-input"
								disabled={isSubmitting}
							/>
							<button
								type="button"
								class="pw-toggle-btn"
								onclick={() => (showPassword = !showPassword)}
								aria-label={showPassword ? 'Hide password' : 'Show password'}
								tabindex="-1"
							>
								{#if showPassword}
									<EyeOff size={16} />
								{:else}
									<Eye size={16} />
								{/if}
							</button>
						</div>
					</div>

					<!-- Preferences & Remember -->
					<div class="options-row">
						<label class="checkbox-container">
							<input type="checkbox" bind:checked={rememberMe} disabled={isSubmitting} />
							<span class="checkbox-custom"></span>
							<span class="checkbox-label">Keep session authenticated (7 days)</span>
						</label>
					</div>

					<!-- Submit Action -->
					<button
						type="submit"
						class="submit-btn"
						disabled={isSubmitting}
						class:submitting={isSubmitting}
					>
						{#if isSubmitting}
							<span class="spinner"></span>
							<span>INITIALIZING STUDIO SESSION...</span>
						{:else}
							<span>ENTER STUDIO</span>
							<ArrowRight size={16} />
						{/if}
					</button>
				</form>

				<!-- Security Affirmation -->
				<div class="security-meta">
					<ShieldCheck size={14} class="sec-icon" />
					<span>Argon2id credential hashing &bull; Rotated single-use tokens &bull; Zero telemetry leak</span>
				</div>
			</div>

			<!-- Card Footer -->
			<div class="card-footer">
				<span class="footer-prompt">New creator to FRAMORA?</span>
				<a href="/register{page.url.search}" class="register-anchor">
					<span>Create Studio Account</span>
					<Sparkles size={14} />
				</a>
			</div>
		</div>

		<!-- Bottom Copyright / Architecture Tag -->
		<div class="auth-sub-footer">
			<span>FRAMORA WORKSPACE ENGINE // BUILD MMXXVI</span>
		</div>
	</div>
</div>

<style>
	.auth-viewport {
		min-height: 100vh;
		width: 100%;
		background-color: var(--bg-void);
		display: flex;
		align-items: center;
		justify-content: center;
		position: relative;
		overflow-x: hidden;
		padding: var(--space-8) var(--space-4);
	}

	.ambient-glow {
		position: absolute;
		top: 15%;
		left: 50%;
		transform: translateX(-50%);
		width: 600px;
		height: 380px;
		background: radial-gradient(circle, rgba(212, 255, 0, 0.04) 0%, rgba(5, 5, 7, 0) 70%);
		pointer-events: none;
		z-index: 0;
	}

	.grid-overlay {
		position: absolute;
		inset: 0;
		background-image: linear-gradient(rgba(255, 255, 255, 0.02) 1px, transparent 1px),
			linear-gradient(90deg, rgba(255, 255, 255, 0.02) 1px, transparent 1px);
		background-size: 48px 48px;
		pointer-events: none;
		z-index: 0;
	}

	.auth-container {
		position: relative;
		z-index: 1;
		width: 100%;
		max-width: 460px;
		display: flex;
		flex-direction: column;
		gap: var(--space-6);
	}

	.auth-header {
		display: flex;
		align-items: center;
		justify-content: space-between;
		padding: 0 var(--space-2);
	}

	.brand-anchor {
		display: inline-flex;
		text-decoration: none;
	}

	.node-tag {
		display: flex;
		align-items: center;
		gap: var(--space-2);
		background: var(--bg-surface-elevated);
		border: 1px solid var(--border-subtle);
		padding: 4px 10px;
		border-radius: var(--radius-xs);
	}

	.pulse-indicator {
		width: 6px;
		height: 6px;
		border-radius: 50%;
		background: var(--color-lime);
		box-shadow: 0 0 8px var(--color-lime);
		animation: pulse-glow 2s infinite ease-in-out;
	}

	@keyframes pulse-glow {
		0%, 100% { opacity: 1; transform: scale(1); }
		50% { opacity: 0.4; transform: scale(0.85); }
	}

	.mono-label {
		font-family: var(--font-mono);
		font-size: 0.65rem;
		letter-spacing: 0.12em;
		color: var(--text-secondary);
	}

	.auth-card {
		background: var(--bg-canvas);
		border: 1px solid var(--border-medium);
		border-radius: var(--radius-sm);
		box-shadow: 0 20px 40px rgba(0, 0, 0, 0.6);
		overflow: hidden;
		position: relative;
	}

	.card-accent-bar {
		height: 2px;
		width: 100%;
		background: linear-gradient(90deg, transparent 0%, var(--color-lime) 50%, transparent 100%);
	}

	.card-body {
		padding: var(--space-8);
		display: flex;
		flex-direction: column;
		gap: var(--space-6);
	}

	.title-block {
		display: flex;
		flex-direction: column;
		gap: 6px;
	}

	.auth-title {
		font-family: var(--font-display);
		font-size: 1.85rem;
		font-weight: 800;
		letter-spacing: 0.04em;
		color: var(--text-primary);
		line-height: 1.1;
	}

	.auth-subtitle {
		font-size: 0.85rem;
		color: var(--text-secondary);
		line-height: 1.4;
	}

	.error-banner {
		display: flex;
		align-items: center;
		gap: var(--space-3);
		padding: var(--space-3) var(--space-4);
		background: rgba(239, 68, 68, 0.1);
		border: 1px solid rgba(239, 68, 68, 0.35);
		border-radius: var(--radius-xs);
		color: #fca5a5;
		font-size: 0.82rem;
	}

	.error-banner :global(.error-icon) {
		flex-shrink: 0;
		color: #ef4444;
	}

	.auth-form {
		display: flex;
		flex-direction: column;
		gap: var(--space-5);
	}

	.form-group {
		display: flex;
		flex-direction: column;
		gap: var(--space-2);
	}

	.label-row {
		display: flex;
		justify-content: space-between;
		align-items: baseline;
	}

	.field-label {
		font-family: var(--font-mono);
		font-size: 0.72rem;
		font-weight: 600;
		letter-spacing: 0.08em;
		color: var(--text-secondary);
	}

	.field-spec {
		font-family: var(--font-mono);
		font-size: 0.65rem;
		color: var(--text-muted);
	}

	.forgot-link {
		font-size: 0.75rem;
		color: var(--color-lime);
		text-decoration: none;
		transition: opacity var(--duration-fast);
	}

	.forgot-link:hover {
		text-decoration: underline;
		opacity: 0.85;
	}

	.input-wrapper {
		position: relative;
		display: flex;
		align-items: center;
	}

	.input-icon {
		position: absolute;
		left: 14px;
		color: var(--text-muted);
		pointer-events: none;
		display: flex;
		align-items: center;
	}

	.auth-input {
		width: 100%;
		background: var(--bg-surface);
		border: 1px solid var(--border-medium);
		color: var(--text-primary);
		padding: 12px 14px 12px 42px;
		border-radius: var(--radius-xs);
		font-size: 0.88rem;
		font-family: var(--font-sans);
		transition: border-color var(--duration-fast), box-shadow var(--duration-fast);
	}

	.auth-input:focus {
		outline: none;
		border-color: var(--color-lime);
		box-shadow: 0 0 0 1px var(--color-lime);
	}

	.auth-input::placeholder {
		color: var(--text-dim);
	}

	.auth-input:disabled {
		opacity: 0.6;
		cursor: not-allowed;
	}

	.pw-toggle-btn {
		position: absolute;
		right: 12px;
		background: transparent;
		border: none;
		color: var(--text-muted);
		cursor: pointer;
		display: flex;
		align-items: center;
		padding: 4px;
		transition: color var(--duration-fast);
	}

	.pw-toggle-btn:hover {
		color: var(--text-primary);
	}

	.options-row {
		display: flex;
		align-items: center;
		justify-content: space-between;
	}

	.checkbox-container {
		display: flex;
		align-items: center;
		gap: var(--space-2);
		cursor: pointer;
		user-select: none;
	}

	.checkbox-container input {
		position: absolute;
		opacity: 0;
		cursor: pointer;
	}

	.checkbox-custom {
		width: 16px;
		height: 16px;
		border: 1px solid var(--border-strong);
		border-radius: var(--radius-xs);
		background: var(--bg-surface);
		display: inline-flex;
		align-items: center;
		justify-content: center;
		transition: background-color var(--duration-fast), border-color var(--duration-fast);
	}

	.checkbox-container input:checked ~ .checkbox-custom {
		background: var(--color-lime);
		border-color: var(--color-lime);
	}

	.checkbox-container input:checked ~ .checkbox-custom::after {
		content: '';
		width: 4px;
		height: 8px;
		border: solid var(--color-lime-text);
		border-width: 0 2px 2px 0;
		transform: rotate(45deg);
		margin-bottom: 2px;
	}

	.checkbox-label {
		font-size: 0.78rem;
		color: var(--text-secondary);
	}

	.submit-btn {
		display: flex;
		align-items: center;
		justify-content: center;
		gap: var(--space-3);
		background: var(--color-lime);
		color: var(--color-lime-text);
		border: none;
		padding: 13px 20px;
		border-radius: var(--radius-xs);
		font-family: var(--font-display);
		font-size: 0.95rem;
		font-weight: 800;
		letter-spacing: 0.08em;
		cursor: pointer;
		transition: background-color var(--duration-fast), transform var(--duration-fast), box-shadow var(--duration-fast);
	}

	.submit-btn:hover:not(:disabled) {
		background: var(--color-lime-hover);
		transform: translateY(-1px);
		box-shadow: 0 4px 18px var(--color-lime-glow);
	}

	.submit-btn:active:not(:disabled) {
		transform: translateY(0);
	}

	.submit-btn:disabled {
		opacity: 0.65;
		cursor: not-allowed;
	}

	.spinner {
		width: 14px;
		height: 14px;
		border: 2px solid var(--color-lime-text);
		border-top-color: transparent;
		border-radius: 50%;
		animation: spin 0.8s linear infinite;
	}

	@keyframes spin {
		to { transform: rotate(360deg); }
	}

	.security-meta {
		display: flex;
		align-items: center;
		gap: var(--space-2);
		font-size: 0.68rem;
		color: var(--text-muted);
		border-top: 1px solid var(--border-subtle);
		padding-top: var(--space-4);
	}

	.security-meta :global(.sec-icon) {
		color: var(--color-lime);
		flex-shrink: 0;
	}

	.card-footer {
		background: var(--bg-surface);
		border-top: 1px solid var(--border-subtle);
		padding: var(--space-4) var(--space-8);
		display: flex;
		align-items: center;
		justify-content: space-between;
	}

	.footer-prompt {
		font-size: 0.8rem;
		color: var(--text-secondary);
	}

	.register-anchor {
		display: inline-flex;
		align-items: center;
		gap: 6px;
		color: var(--color-lime);
		text-decoration: none;
		font-size: 0.82rem;
		font-weight: 600;
		transition: opacity var(--duration-fast);
	}

	.register-anchor:hover {
		opacity: 0.85;
		text-decoration: underline;
	}

	.auth-sub-footer {
		text-align: center;
		font-family: var(--font-mono);
		font-size: 0.62rem;
		color: var(--text-muted);
		letter-spacing: 0.1em;
	}
</style>
