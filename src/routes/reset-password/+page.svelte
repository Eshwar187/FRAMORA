<script lang="ts">
	import { onMount } from 'svelte';
	import { page } from '$app/state';
	import { AuthClient } from '$lib/api/authClient';
	import Logo from '$lib/components/Logo.svelte';
	import { evaluatePasswordStrength } from '$lib/utils/passwordStrength';
	import {
		Lock,
		Eye,
		EyeOff,
		ArrowRight,
		AlertCircle,
		CheckCircle2,
		ShieldCheck,
		Check,
		RotateCcw
	} from 'lucide-svelte';

	let token = $state('');
	let isValidating = $state(true);
	let tokenValid = $state(false);
	let tokenAccountEmail = $state<string | null>(null);

	let newPassword = $state('');
	let confirmPassword = $state('');
	let showPassword = $state(false);
	let showConfirmPassword = $state(false);

	let isSubmitting = $state(false);
	let errorMessage = $state<string | null>(null);
	let successMessage = $state<string | null>(null);

	let strength = $derived(evaluatePasswordStrength(newPassword));
	let passwordsMatch = $derived(
		newPassword.length > 0 && confirmPassword.length > 0 && newPassword === confirmPassword
	);
	let hasConfirmMismatch = $derived(confirmPassword.length > 0 && newPassword !== confirmPassword);

	onMount(async () => {
		token = page.url.searchParams.get('token') || '';
		if (!token) {
			isValidating = false;
			tokenValid = false;
			errorMessage = 'No password reset security token was provided.';
			return;
		}

		try {
			const res = await AuthClient.validateResetToken(token);
			tokenValid = res.valid;
			tokenAccountEmail = res.email || null;
			if (!res.valid) {
				errorMessage = res.message || 'This password reset link is invalid or has expired.';
			}
		} catch (err: any) {
			tokenValid = false;
			errorMessage = err?.message || 'Failed to validate reset token signature.';
		} finally {
			isValidating = false;
		}
	});

	async function handleSubmit(e: SubmitEvent) {
		e.preventDefault();
		errorMessage = null;

		if (newPassword.length < 8) {
			errorMessage = 'Password must be at least 8 characters long.';
			return;
		}

		if (newPassword !== confirmPassword) {
			errorMessage = 'Passwords do not match.';
			return;
		}

		isSubmitting = true;
		try {
			const res = await AuthClient.resetPassword({
				token,
				new_password: newPassword
			});
			successMessage = res.message || 'Your password has been reset successfully.';
		} catch (err: any) {
			errorMessage = err?.message || 'Failed to reset password. Token may have expired.';
		} finally {
			isSubmitting = false;
		}
	}
</script>

<svelte:head>
	<title>Set New Password — FRAMORA Creative Studio</title>
	<meta name="description" content="Set a new secure password for your FRAMORA account." />
</svelte:head>

<div class="auth-viewport">
	<div class="ambient-glow"></div>
	<div class="grid-overlay"></div>

	<div class="auth-container">
		<header class="auth-header">
			<a href="/" class="brand-anchor" aria-label="FRAMORA Home">
				<Logo size="md" interactive={true} />
			</a>
			<div class="node-tag">
				<span class="pulse-indicator"></span>
				<span class="mono-label">CREDENTIAL MUTATION NODE</span>
			</div>
		</header>

		<div class="auth-card">
			<div class="card-accent-bar"></div>

			<div class="card-body">
				<div class="title-block">
					<h1 class="auth-title">SET NEW PASSWORD</h1>
					<p class="auth-subtitle">
						{#if tokenAccountEmail}
							Updating credentials for <strong class="account-highlight">{tokenAccountEmail}</strong>
						{:else}
							Configure a new high-entropy master password for your workspace.
						{/if}
					</p>
				</div>

				{#if isValidating}
					<div class="validating-box">
						<span class="spinner"></span>
						<span class="validating-text">VALIDATING CRYPTOGRAPHIC RESET TOKEN...</span>
					</div>
				{:else if successMessage}
					<div class="success-banner" role="status">
						<CheckCircle2 size={18} class="success-icon" />
						<div class="success-content">
							<span class="success-title">CREDENTIALS UPDATED</span>
							<p class="success-text">{successMessage}</p>
						</div>
					</div>

					<a href="/login" class="submit-btn direct-login-btn">
						<span>SIGN IN TO WORKSPACE</span>
						<ArrowRight size={16} />
					</a>
				{:else if !tokenValid}
					<div class="error-banner" role="alert">
						<AlertCircle size={16} class="error-icon" />
						<span class="error-text">{errorMessage || 'Invalid or expired token.'}</span>
					</div>

					<div class="expired-guidance">
						<p class="guidance-text">
							For security, password reset links expire after 15 minutes and can only be used once.
						</p>
						<a href="/forgot-password" class="request-new-btn">
							<RotateCcw size={14} />
							<span>Request a New Reset Link</span>
						</a>
					</div>
				{:else}
					{#if errorMessage}
						<div class="error-banner" role="alert">
							<AlertCircle size={16} class="error-icon" />
							<span class="error-text">{errorMessage}</span>
						</div>
					{/if}

					<form onsubmit={handleSubmit} class="auth-form" novalidate>
						<!-- New Password -->
						<div class="form-group">
							<div class="label-row">
								<label for="newPassword" class="field-label">NEW MASTER PASSWORD</label>
								<span class="strength-pill" style="color: {strength.color};">
									{strength.label.toUpperCase()}
								</span>
							</div>
							<div class="input-wrapper">
								<span class="input-icon">
									<Lock size={16} />
								</span>
								<input
									id="newPassword"
									type={showPassword ? 'text' : 'password'}
									bind:value={newPassword}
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

							<!-- Strength Meter -->
							{#if newPassword.length > 0}
								<div class="strength-bar-track">
									<div
										class="strength-bar-fill"
										style="width: {Math.max(15, (strength.score / 4) * 100)}%; background-color: {strength.color};"
									></div>
								</div>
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
										<span>Special</span>
									</div>
								</div>
							{/if}
						</div>

						<!-- Confirm Password -->
						<div class="form-group">
							<div class="label-row">
								<label for="confirmPassword" class="field-label">CONFIRM NEW PASSWORD</label>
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
									placeholder="Re-enter new password"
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

						<button
							type="submit"
							class="submit-btn"
							disabled={isSubmitting}
							class:submitting={isSubmitting}
						>
							{#if isSubmitting}
								<span class="spinner"></span>
								<span>ROTATING MASTER CREDENTIALS...</span>
							{:else}
								<span>UPDATE PASSWORD &amp; SIGN IN</span>
								<ArrowRight size={16} />
							{/if}
						</button>
					</form>
				{/if}

				<div class="security-meta">
					<ShieldCheck size={14} class="sec-icon" />
					<span>Single-use token invalidation &bull; Terminating existing device sessions</span>
				</div>
			</div>

			<div class="card-footer">
				<a href="/login" class="back-anchor">
					<span>Return to Sign In</span>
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

	.account-highlight {
		color: var(--color-lime);
	}

	.validating-box {
		display: flex;
		align-items: center;
		gap: var(--space-3);
		padding: var(--space-6);
		background: var(--bg-surface);
		border: 1px solid var(--border-subtle);
		border-radius: var(--radius-xs);
		justify-content: center;
	}

	.validating-text {
		font-family: var(--font-mono);
		font-size: 0.72rem;
		letter-spacing: 0.08em;
		color: var(--text-secondary);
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

	.success-banner {
		display: flex;
		align-items: flex-start;
		gap: var(--space-3);
		padding: var(--space-4);
		background: rgba(212, 255, 0, 0.08);
		border: 1px solid rgba(212, 255, 0, 0.35);
		border-radius: var(--radius-xs);
	}

	.success-banner :global(.success-icon) {
		color: var(--color-lime);
		flex-shrink: 0;
		margin-top: 2px;
	}

	.success-content {
		display: flex;
		flex-direction: column;
		gap: 4px;
	}

	.success-title {
		font-family: var(--font-mono);
		font-size: 0.72rem;
		font-weight: 700;
		letter-spacing: 0.1em;
		color: var(--color-lime);
	}

	.success-text {
		font-size: 0.84rem;
		color: var(--text-primary);
		line-height: 1.4;
	}

	.expired-guidance {
		display: flex;
		flex-direction: column;
		gap: var(--space-3);
		padding: var(--space-4);
		background: var(--bg-surface-elevated);
		border-radius: var(--radius-xs);
	}

	.guidance-text {
		font-size: 0.8rem;
		color: var(--text-secondary);
		line-height: 1.4;
	}

	.request-new-btn {
		display: inline-flex;
		align-items: center;
		justify-content: center;
		gap: var(--space-2);
		background: var(--bg-surface);
		color: var(--color-lime);
		border: 1px solid var(--border-lime);
		padding: 10px 16px;
		border-radius: var(--radius-xs);
		font-size: 0.82rem;
		font-weight: 600;
		text-decoration: none;
		transition: background-color var(--duration-fast);
	}

	.request-new-btn:hover {
		background: var(--color-lime-dim);
	}

	.auth-form {
		display: flex;
		flex-direction: column;
		gap: var(--space-5);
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
	}

	.crit-dot {
		width: 4px;
		height: 4px;
		border-radius: 50%;
		background: var(--text-muted);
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
		text-decoration: none;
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
		border: 2px solid var(--color-lime);
		border-top-color: transparent;
		border-radius: 50%;
		animation: spin 0.8s linear infinite;
	}

	.submit-btn .spinner {
		border-color: var(--color-lime-text);
		border-top-color: transparent;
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
	}

	.back-anchor {
		color: var(--text-secondary);
		text-decoration: none;
		font-size: 0.82rem;
		transition: color var(--duration-fast);
	}

	.back-anchor:hover {
		color: var(--color-lime);
	}

	.auth-sub-footer {
		text-align: center;
		font-family: var(--font-mono);
		font-size: 0.62rem;
		color: var(--text-muted);
		letter-spacing: 0.1em;
	}
</style>
