<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { auth } from '$lib/stores/authStore.svelte';
	import Logo from '$lib/components/Logo.svelte';
	import { evaluatePasswordStrength } from '$lib/utils/passwordStrength';
	import {
		User as UserIcon,
		Mail,
		Lock,
		Eye,
		EyeOff,
		ArrowRight,
		AlertCircle,
		Check,
		ShieldCheck,
		Sparkles
	} from 'lucide-svelte';

	let fullName = $state('');
	let email = $state('');
	let password = $state('');
	let confirmPassword = $state('');
	let agreeTerms = $state(false);

	let showPassword = $state(false);
	let showConfirmPassword = $state(false);
	let isSubmitting = $state(false);
	let errorMessage = $state<string | null>(null);

	// Reactive password strength evaluation
	let strength = $derived(evaluatePasswordStrength(password));
	let passwordsMatch = $derived(password.length > 0 && confirmPassword.length > 0 && password === confirmPassword);
	let hasConfirmMismatch = $derived(confirmPassword.length > 0 && password !== confirmPassword);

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

		const cleanName = fullName.trim();
		const cleanEmail = email.trim();

		if (!cleanEmail) {
			errorMessage = 'Please provide a valid creator email address.';
			return;
		}

		if (password.length < 8) {
			errorMessage = 'Password must contain at least 8 characters.';
			return;
		}

		if (password !== confirmPassword) {
			errorMessage = 'Passwords do not match. Please verify both entries.';
			return;
		}

		if (!agreeTerms) {
			errorMessage = 'You must acknowledge the Studio Terms of Service and Privacy Policy.';
			return;
		}

		isSubmitting = true;
		try {
			await auth.register({
				email: cleanEmail,
				password,
				full_name: cleanName || undefined
			});
			const dest = getSafeRedirect();
			goto(dest);
		} catch (err: any) {
			errorMessage = err?.message || 'Registration failed. An account with this email may already exist.';
		} finally {
			isSubmitting = false;
		}
	}
</script>

<svelte:head>
	<title>Create Studio Account — FRAMORA</title>
	<meta name="description" content="Register your account for the FRAMORA AI video editing studio." />
</svelte:head>

<div class="auth-viewport">
	<div class="ambient-glow"></div>
	<div class="grid-overlay"></div>

	<div class="auth-container">
		<!-- Header -->
		<header class="auth-header">
			<a href="/" class="brand-anchor" aria-label="FRAMORA Home">
				<Logo size="md" interactive={true} />
			</a>
			<div class="node-tag">
				<span class="pulse-indicator"></span>
				<span class="mono-label">CREATOR REGISTRATION NODE</span>
			</div>
		</header>

		<!-- Card -->
		<div class="auth-card">
			<div class="card-accent-bar"></div>

			<div class="card-body">
				<div class="title-block">
					<h1 class="auth-title">CREATE STUDIO ACCOUNT</h1>
					<p class="auth-subtitle">Provision your 5 GB multi-track storage quota and AI editing pipeline.</p>
				</div>

				{#if errorMessage}
					<div class="error-banner" role="alert">
						<AlertCircle size={16} class="error-icon" />
						<span class="error-text">{errorMessage}</span>
					</div>
				{/if}

				<form onsubmit={handleSubmit} class="auth-form" novalidate>
					<!-- Full Name -->
					<div class="form-group">
						<div class="label-row">
							<label for="fullName" class="field-label">CREATOR / STUDIO NAME</label>
							<span class="field-spec">OPTIONAL</span>
						</div>
						<div class="input-wrapper">
							<span class="input-icon">
								<UserIcon size={16} />
							</span>
							<input
								id="fullName"
								type="text"
								bind:value={fullName}
								placeholder="e.g. Alex Vance or Apex Media"
								autocomplete="name"
								class="auth-input"
								disabled={isSubmitting}
							/>
						</div>
					</div>

					<!-- Email Field -->
					<div class="form-group">
						<div class="label-row">
							<label for="email" class="field-label">STUDIO EMAIL</label>
							<span class="field-spec">REQUIRED</span>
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
							<label for="password" class="field-label">MASTER PASSWORD</label>
							<span class="strength-pill" style="color: {strength.color};">
								{strength.label.toUpperCase()}
							</span>
						</div>
						<div class="input-wrapper">
							<span class="input-icon">
								<Lock size={16} />
							</span>
							<input
								id="password"
								type={showPassword ? 'text' : 'password'}
								bind:value={password}
								placeholder="Minimum 8 characters"
								required
								autocomplete="new-password"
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

						<!-- Strength Meter Bar -->
						{#if password.length > 0}
							<div class="strength-bar-track">
								<div
									class="strength-bar-fill"
									style="width: {Math.max(15, (strength.score / 4) * 100)}%; background-color: {strength.color};"
								></div>
							</div>

							<!-- Strength Criteria Checklist -->
							<div class="criteria-grid">
								<div class="criteria-item" class:met={strength.hasMinLength}>
									<span class="crit-dot"></span>
									<span>8+ Chars</span>
								</div>
								<div class="criteria-item" class:met={strength.hasUppercase}>
									<span class="crit-dot"></span>
									<span>Uppercase</span>
								</div>
								<div class="criteria-item" class:met={strength.hasNumber}>
									<span class="crit-dot"></span>
									<span>Number</span>
								</div>
								<div class="criteria-item" class:met={strength.hasSpecial}>
									<span class="crit-dot"></span>
									<span>Special Char</span>
								</div>
							</div>
						{/if}
					</div>

					<!-- Confirm Password Field -->
					<div class="form-group">
						<div class="label-row">
							<label for="confirmPassword" class="field-label">CONFIRM PASSWORD</label>
							{#if passwordsMatch}
								<span class="match-badge match">
									<Check size={11} /> MATCH
								</span>
							{:else if hasConfirmMismatch}
								<span class="match-badge mismatch">MISMATCH</span>
							{/if}
						</div>
						<div class="input-wrapper">
							<span class="input-icon">
								<Lock size={16} />
							</span>
							<input
								id="confirmPassword"
								type={showConfirmPassword ? 'text' : 'password'}
								bind:value={confirmPassword}
								placeholder="Re-enter password"
								required
								autocomplete="new-password"
								class="auth-input"
								class:input-error={hasConfirmMismatch}
								disabled={isSubmitting}
							/>
							<button
								type="button"
								class="pw-toggle-btn"
								onclick={() => (showConfirmPassword = !showConfirmPassword)}
								aria-label={showConfirmPassword ? 'Hide confirm password' : 'Show confirm password'}
								tabindex="-1"
							>
								{#if showConfirmPassword}
									<EyeOff size={16} />
								{:else}
									<Eye size={16} />
								{/if}
							</button>
						</div>
					</div>

					<!-- Terms Agreement -->
					<div class="terms-group">
						<label class="checkbox-container">
							<input type="checkbox" bind:checked={agreeTerms} disabled={isSubmitting} />
							<span class="checkbox-custom"></span>
							<span class="checkbox-label">
								I agree to the <a href="/#specs" class="inline-link" target="_blank">Terms of Service</a>
								and <a href="/#specs" class="inline-link" target="_blank">Privacy Policy</a>.
							</span>
						</label>
					</div>

					<!-- Submit Button -->
					<button
						type="submit"
						class="submit-btn"
						disabled={isSubmitting}
						class:submitting={isSubmitting}
					>
						{#if isSubmitting}
							<span class="spinner"></span>
							<span>PROVISIONING CREATOR ACCOUNT...</span>
						{:else}
							<span>ACTIVATE WORKSPACE</span>
							<ArrowRight size={16} />
						{/if}
					</button>
				</form>

				<div class="security-meta">
					<ShieldCheck size={14} class="sec-icon" />
					<span>Single-tenant data isolation &bull; 5 GB free NVMe storage quota &bull; Private uploads</span>
				</div>
			</div>

			<!-- Card Footer -->
			<div class="card-footer">
				<span class="footer-prompt">Already have an account?</span>
				<a href="/login{page.url.search}" class="login-anchor">
					<span>Sign In to Studio</span>
					<ArrowRight size={14} />
				</a>
			</div>
		</div>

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
		max-width: 480px;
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
		gap: var(--space-5);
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
		gap: var(--space-4);
	}

	.form-group {
		display: flex;
		flex-direction: column;
		gap: 6px;
	}

	.label-row {
		display: flex;
		justify-content: space-between;
		align-items: center;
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

	.strength-pill {
		font-family: var(--font-mono);
		font-size: 0.68rem;
		font-weight: 700;
		letter-spacing: 0.08em;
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

	.auth-input.input-error {
		border-color: #ef4444;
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

	.strength-bar-track {
		width: 100%;
		height: 3px;
		background: var(--bg-surface-elevated);
		border-radius: 2px;
		overflow: hidden;
		margin-top: 4px;
	}

	.strength-bar-fill {
		height: 100%;
		transition: width var(--duration-normal), background-color var(--duration-normal);
	}

	.criteria-grid {
		display: grid;
		grid-template-columns: repeat(4, 1fr);
		gap: 6px;
		margin-top: 4px;
	}

	.criteria-item {
		display: flex;
		align-items: center;
		gap: 4px;
		font-size: 0.66rem;
		font-family: var(--font-mono);
		color: var(--text-muted);
		transition: color var(--duration-fast);
	}

	.crit-dot {
		width: 4px;
		height: 4px;
		border-radius: 50%;
		background: var(--text-muted);
		transition: background var(--duration-fast);
	}

	.criteria-item.met {
		color: var(--color-lime);
	}

	.criteria-item.met .crit-dot {
		background: var(--color-lime);
		box-shadow: 0 0 4px var(--color-lime);
	}

	.match-badge {
		font-family: var(--font-mono);
		font-size: 0.65rem;
		font-weight: 700;
		letter-spacing: 0.08em;
		display: inline-flex;
		align-items: center;
		gap: 3px;
	}

	.match-badge.match {
		color: var(--color-lime);
	}

	.match-badge.mismatch {
		color: #ef4444;
	}

	.terms-group {
		margin-top: var(--space-1);
	}

	.checkbox-container {
		display: flex;
		align-items: flex-start;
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
		margin-top: 2px;
		border: 1px solid var(--border-strong);
		border-radius: var(--radius-xs);
		background: var(--bg-surface);
		display: inline-flex;
		align-items: center;
		justify-content: center;
		flex-shrink: 0;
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
		line-height: 1.4;
	}

	.inline-link {
		color: var(--color-lime);
		text-decoration: underline;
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
		margin-top: var(--space-2);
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

	.login-anchor {
		display: inline-flex;
		align-items: center;
		gap: 6px;
		color: var(--color-lime);
		text-decoration: none;
		font-size: 0.82rem;
		font-weight: 600;
		transition: opacity var(--duration-fast);
	}

	.login-anchor:hover {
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
