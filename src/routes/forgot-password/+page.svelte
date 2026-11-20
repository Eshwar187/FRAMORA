<script lang="ts">
	import { AuthClient } from '$lib/api/authClient';
	import Logo from '$lib/components/Logo.svelte';
	import { Mail, ArrowLeft, ArrowRight, AlertCircle, CheckCircle2, KeyRound } from 'lucide-svelte';

	let email = $state('');
	let isSubmitting = $state(false);
	let errorMessage = $state<string | null>(null);
	let successMessage = $state<string | null>(null);
	let devResetToken = $state<string | null>(null);

	async function handleSubmit(e: SubmitEvent) {
		e.preventDefault();
		errorMessage = null;
		successMessage = null;
		devResetToken = null;

		const cleanEmail = email.trim();
		if (!cleanEmail) {
			errorMessage = 'Please provide your account email address.';
			return;
		}

		isSubmitting = true;
		try {
			const res = await AuthClient.forgotPassword(cleanEmail);
			successMessage = res.message || 'Password reset instructions have been dispatched.';
			if (res.dev_reset_token) {
				devResetToken = res.dev_reset_token;
			}
		} catch (err: any) {
			errorMessage = err?.message || 'Failed to dispatch password reset request.';
		} finally {
			isSubmitting = false;
		}
	}
</script>

<svelte:head>
	<title>Reset Password — FRAMORA Creative Studio</title>
	<meta name="description" content="Recover access to your FRAMORA creative studio workspace." />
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
				<span class="mono-label">CREDENTIAL RECOVERY NODE</span>
			</div>
		</header>

		<!-- Card -->
		<div class="auth-card">
			<div class="card-accent-bar"></div>

			<div class="card-body">
				<div class="title-block">
					<h1 class="auth-title">PASSWORD RECOVERY</h1>
					<p class="auth-subtitle">Enter your verified email to generate a secure 15-minute reset link.</p>
				</div>

				{#if errorMessage}
					<div class="error-banner" role="alert">
						<AlertCircle size={16} class="error-icon" />
						<span class="error-text">{errorMessage}</span>
					</div>
				{/if}

				{#if successMessage}
					<div class="success-banner" role="status">
						<CheckCircle2 size={18} class="success-icon" />
						<div class="success-content">
							<span class="success-title">DISPATCH COMPLETE</span>
							<p class="success-text">{successMessage}</p>
						</div>
					</div>

					<!-- Development Delivery Sandbox Box -->
					{#if devResetToken}
						<div class="dev-box">
							<div class="dev-header">
								<KeyRound size={14} class="dev-icon" />
								<span class="dev-badge">LOCAL DEV DELIVERY MODE</span>
							</div>
							<p class="dev-notice">
								Email transport is currently in local development mode. You can proceed directly using the link below:
							</p>
							<a href="/reset-password?token={devResetToken}" class="dev-action-btn">
								<span>Open Password Reset Screen</span>
								<ArrowRight size={14} />
							</a>
						</div>
					{/if}
				{:else}
					<form onsubmit={handleSubmit} class="auth-form" novalidate>
						<div class="form-group">
							<div class="label-row">
								<label for="email" class="field-label">VERIFIED ACCOUNT EMAIL</label>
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

						<button
							type="submit"
							class="submit-btn"
							disabled={isSubmitting}
							class:submitting={isSubmitting}
						>
							{#if isSubmitting}
								<span class="spinner"></span>
								<span>DISPATCHING SECURITY TOKEN...</span>
							{:else}
								<span>SEND RECOVERY INSTRUCTIONS</span>
								<ArrowRight size={16} />
							{/if}
						</button>
					</form>
				{/if}
			</div>

			<!-- Card Footer -->
			<div class="card-footer">
				<a href="/login" class="back-anchor">
					<ArrowLeft size={14} />
					<span>Back to Sign In</span>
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

	.dev-box {
		display: flex;
		flex-direction: column;
		gap: var(--space-3);
		padding: var(--space-4);
		background: var(--bg-surface-elevated);
		border: 1px dashed var(--border-medium);
		border-radius: var(--radius-xs);
	}

	.dev-header {
		display: flex;
		align-items: center;
		gap: var(--space-2);
	}

	.dev-header :global(.dev-icon) {
		color: var(--color-lime);
	}

	.dev-badge {
		font-family: var(--font-mono);
		font-size: 0.65rem;
		font-weight: 700;
		letter-spacing: 0.08em;
		color: var(--color-lime);
	}

	.dev-notice {
		font-size: 0.78rem;
		color: var(--text-secondary);
		line-height: 1.4;
	}

	.dev-action-btn {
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

	.dev-action-btn:hover {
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

	.card-footer {
		background: var(--bg-surface);
		border-top: 1px solid var(--border-subtle);
		padding: var(--space-4) var(--space-8);
		display: flex;
		align-items: center;
	}

	.back-anchor {
		display: inline-flex;
		align-items: center;
		gap: 6px;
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
