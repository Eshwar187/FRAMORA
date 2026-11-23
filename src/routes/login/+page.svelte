<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { auth } from '$lib/stores/authStore.svelte';
	import Logo from '$lib/components/Logo.svelte';
	import { Lock, Mail, Eye, EyeOff, ArrowRight, AlertCircle, ShieldCheck } from 'lucide-svelte';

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
		return '/workspace';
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

<div class="auth-screen">
	<!-- Atmospheric background -->
	<div class="bg-atmosphere" aria-hidden="true">
		<div class="atm-radial atm-radial-1"></div>
		<div class="atm-radial atm-radial-2"></div>
	</div>

	<!-- Split layout -->
	<div class="auth-split">
		<!-- LEFT PANEL — Brand & editorial -->
		<div class="auth-left" aria-hidden="true">
			<div class="left-inner">
				<!-- Logo -->
				<a href="/" class="left-logo-link" tabindex="-1">
					<Logo size="md" interactive={false} />
				</a>

				<!-- Editorial headline -->
				<div class="editorial-block">
					<h2 class="editorial-headline">Your next great<br/>edit starts here.</h2>
					<p class="editorial-desc">
						AI-powered video editing that understands your creative vision.
						Timeline tools, smart captions, and intelligent Shorts — all in one studio.
					</p>
				</div>

				<!-- Abstract cinematic visual -->
				<div class="cinematic-visual" role="presentation">
					<!-- Timeline track visual -->
					<div class="timeline-visual">
						<div class="tl-label">Timeline</div>
						<div class="tl-tracks">
							<div class="tl-track">
								<div class="tl-clip tl-clip-a"></div>
								<div class="tl-clip tl-clip-b"></div>
								<div class="tl-clip tl-clip-c"></div>
							</div>
							<div class="tl-track tl-track-audio">
								<div class="tl-waveform">
									{#each Array(28) as _, i}
										<span class="wv-bar" style="height: {12 + Math.sin(i * 0.8) * 10 + Math.cos(i * 1.3) * 8}px;"></span>
									{/each}
								</div>
							</div>
							<div class="tl-track tl-track-b">
								<div class="tl-clip tl-clip-d"></div>
								<div class="tl-clip tl-clip-e"></div>
							</div>
						</div>
						<div class="tl-playhead"></div>
					</div>

					<!-- Feature pills -->
					<div class="feature-pills">
						<span class="fpill">AI Shorts</span>
						<span class="fpill">Smart Captions</span>
						<span class="fpill active">Export 4K</span>
					</div>
				</div>

				<!-- Bottom attribution -->
				<div class="left-footer">
					<span>FRAMORA · AI Video Studio</span>
				</div>
			</div>
		</div>

		<!-- RIGHT PANEL — Form -->
		<div class="auth-right">
			<div class="form-panel">
				<!-- Mobile logo (shown only on small screens) -->
				<div class="mobile-logo">
					<a href="/" aria-label="FRAMORA Home">
						<Logo size="md" interactive={true} />
					</a>
				</div>

				<!-- Form header -->
				<div class="form-header">
					<h1 class="form-title">Welcome back</h1>
					<p class="form-subtitle">Sign in to your studio to continue editing.</p>
				</div>

				{#if errorMessage}
					<div class="error-banner" role="alert">
						<AlertCircle size={15} class="err-icon" />
						<span>{errorMessage}</span>
					</div>
				{/if}

				<form onsubmit={handleSubmit} class="auth-form" novalidate>
					<!-- Email -->
					<div class="field-group">
						<label for="email" class="field-label">Email address</label>
						<div class="input-wrap">
							<span class="input-icon"><Mail size={16} /></span>
							<input
								id="email"
								type="email"
								bind:value={email}
								placeholder="you@studio.com"
								required
								autocomplete="email"
								class="auth-input"
								disabled={isSubmitting}
							/>
						</div>
					</div>

					<!-- Password -->
					<div class="field-group">
						<div class="label-row">
							<label for="password" class="field-label">Password</label>
							<a href="/forgot-password" class="forgot-link">Forgot password?</a>
						</div>
						<div class="input-wrap">
							<span class="input-icon"><Lock size={16} /></span>
							<input
								id="password"
								type={showPassword ? 'text' : 'password'}
								bind:value={password}
								placeholder="••••••••••"
								required
								autocomplete="current-password"
								class="auth-input"
								disabled={isSubmitting}
							/>
							<button
								type="button"
								class="pw-toggle"
								onclick={() => (showPassword = !showPassword)}
								aria-label={showPassword ? 'Hide password' : 'Show password'}
								tabindex="-1"
							>
								{#if showPassword}
									<EyeOff size={15} />
								{:else}
									<Eye size={15} />
								{/if}
							</button>
						</div>
					</div>

					<!-- Remember me -->
					<label class="remember-row">
						<input type="checkbox" bind:checked={rememberMe} disabled={isSubmitting} class="sr-only" />
						<span class="check-box" class:checked={rememberMe}></span>
						<span class="remember-text">Remember me for 7 days</span>
					</label>

					<!-- Submit -->
					<button
						type="submit"
						class="submit-btn"
						disabled={isSubmitting}
					>
						{#if isSubmitting}
							<span class="spinner"></span>
							<span>Signing in…</span>
						{:else}
							<span>Sign In</span>
							<ArrowRight size={16} />
						{/if}
					</button>
				</form>

				<!-- Security note -->
				<div class="security-note">
					<ShieldCheck size={13} class="shield-icon" />
					<span>Encrypted · Secure token rotation · Zero telemetry</span>
				</div>

				<!-- Switch to register -->
				<p class="switch-prompt">
					Don't have an account?
					<a href="/register{page.url.search}" class="switch-link">Create one →</a>
				</p>
			</div>
		</div>
	</div>
</div>

<style>
	/* ── Screen wrapper ── */
	.auth-screen {
		min-height: 100vh;
		width: 100%;
		background-color: #0d0d12;
		display: flex;
		position: relative;
		overflow: hidden;
	}

	/* ── Atmospheric background ── */
	.bg-atmosphere {
		position: absolute;
		inset: 0;
		pointer-events: none;
		z-index: 0;
	}

	.atm-radial {
		position: absolute;
		border-radius: 50%;
		filter: blur(80px);
	}

	.atm-radial-1 {
		width: 600px;
		height: 600px;
		background: radial-gradient(circle, rgba(212, 255, 0, 0.055) 0%, transparent 70%);
		top: -150px;
		left: -100px;
	}

	.atm-radial-2 {
		width: 500px;
		height: 500px;
		background: radial-gradient(circle, rgba(100, 80, 200, 0.045) 0%, transparent 70%);
		bottom: -100px;
		right: 20%;
	}

	/* ── Split layout ── */
	.auth-split {
		position: relative;
		z-index: 1;
		width: 100%;
		display: flex;
		min-height: 100vh;
	}

	/* ═══════════════════════════════════════
	   LEFT PANEL
	═══════════════════════════════════════ */
	.auth-left {
		display: none; /* hidden on mobile */
		width: 55%;
		flex-shrink: 0;
		background: linear-gradient(145deg, #0f0f16 0%, #0a0a0f 50%, #0d0d14 100%);
		border-right: 1px solid rgba(255, 255, 255, 0.07);
		position: relative;
		overflow: hidden;
	}

	.left-inner {
		position: relative;
		z-index: 1;
		height: 100%;
		display: flex;
		flex-direction: column;
		padding: 48px 52px;
	}

	.left-logo-link {
		display: inline-flex;
		text-decoration: none;
		margin-bottom: auto;
	}

	.editorial-block {
		margin: auto 0;
		padding: 32px 0;
	}

	.editorial-headline {
		font-family: var(--font-display);
		font-size: clamp(2.2rem, 3.5vw, 3rem);
		font-weight: 700;
		line-height: 1.1;
		letter-spacing: -0.01em;
		color: var(--text-primary);
		margin: 0 0 20px 0;
	}

	.editorial-desc {
		font-family: var(--font-sans);
		font-size: 0.95rem;
		line-height: 1.65;
		color: var(--text-secondary);
		max-width: 380px;
		margin: 0;
	}

	/* Cinematic timeline visual */
	.cinematic-visual {
		margin-top: 40px;
		display: flex;
		flex-direction: column;
		gap: 16px;
	}

	.timeline-visual {
		background: rgba(255, 255, 255, 0.03);
		border: 1px solid rgba(255, 255, 255, 0.08);
		border-radius: 10px;
		padding: 16px 20px;
		position: relative;
		overflow: hidden;
	}

	.tl-label {
		font-family: var(--font-mono);
		font-size: 0.65rem;
		color: var(--text-muted);
		letter-spacing: 0.08em;
		margin-bottom: 12px;
	}

	.tl-tracks {
		display: flex;
		flex-direction: column;
		gap: 8px;
	}

	.tl-track {
		height: 24px;
		background: rgba(255, 255, 255, 0.02);
		border-radius: 4px;
		display: flex;
		align-items: center;
		gap: 6px;
		padding: 0 4px;
		position: relative;
		overflow: hidden;
	}

	.tl-clip {
		height: 18px;
		border-radius: 3px;
		flex-shrink: 0;
	}

	.tl-clip-a { width: 110px; background: rgba(212, 255, 0, 0.18); border: 1px solid rgba(212, 255, 0, 0.3); }
	.tl-clip-b { width: 70px; background: rgba(100, 120, 200, 0.18); border: 1px solid rgba(100, 120, 200, 0.3); }
	.tl-clip-c { width: 90px; background: rgba(212, 255, 0, 0.12); border: 1px solid rgba(212, 255, 0, 0.22); }
	.tl-clip-d { width: 60px; background: rgba(180, 100, 200, 0.18); border: 1px solid rgba(180, 100, 200, 0.3); }
	.tl-clip-e { width: 130px; background: rgba(100, 180, 220, 0.14); border: 1px solid rgba(100, 180, 220, 0.25); }

	.tl-track-audio {
		height: 32px;
	}

	.tl-waveform {
		display: flex;
		align-items: center;
		gap: 2px;
		height: 100%;
		padding: 0 4px;
	}

	.wv-bar {
		display: inline-block;
		width: 3px;
		background: rgba(212, 255, 0, 0.35);
		border-radius: 2px;
		flex-shrink: 0;
	}

	.tl-track-b {
		height: 20px;
	}

	.tl-playhead {
		position: absolute;
		top: 0;
		left: 48%;
		width: 1px;
		height: 100%;
		background: rgba(212, 255, 0, 0.5);
		pointer-events: none;
	}

	.tl-playhead::before {
		content: '';
		position: absolute;
		top: 0;
		left: -4px;
		width: 9px;
		height: 9px;
		background: var(--color-lime);
		border-radius: 2px;
	}

	/* Feature pills */
	.feature-pills {
		display: flex;
		gap: 8px;
		flex-wrap: wrap;
	}

	.fpill {
		font-family: var(--font-sans);
		font-size: 0.72rem;
		font-weight: 500;
		color: var(--text-secondary);
		background: rgba(255, 255, 255, 0.05);
		border: 1px solid rgba(255, 255, 255, 0.1);
		border-radius: 20px;
		padding: 4px 12px;
		transition: color 180ms, background 180ms;
	}

	.fpill.active {
		color: var(--color-lime);
		background: rgba(212, 255, 0, 0.08);
		border-color: rgba(212, 255, 0, 0.25);
	}

	.left-footer {
		margin-top: auto;
		padding-top: 24px;
		font-size: 0.72rem;
		color: var(--text-muted);
		letter-spacing: 0.04em;
	}

	/* ═══════════════════════════════════════
	   RIGHT PANEL — Form area
	═══════════════════════════════════════ */
	.auth-right {
		flex: 1;
		display: flex;
		align-items: center;
		justify-content: center;
		padding: 40px 24px;
		min-height: 100vh;
	}

	.form-panel {
		width: 100%;
		max-width: 400px;
		display: flex;
		flex-direction: column;
		gap: 24px;
	}

	/* Mobile logo */
	.mobile-logo {
		display: flex;
		margin-bottom: 4px;
	}

	.mobile-logo a {
		display: inline-flex;
		text-decoration: none;
	}

	/* Form header */
	.form-header {
		display: flex;
		flex-direction: column;
		gap: 6px;
	}

	.form-title {
		font-family: var(--font-sans);
		font-size: 1.75rem;
		font-weight: 700;
		color: var(--text-primary);
		line-height: 1.2;
		margin: 0;
		letter-spacing: -0.01em;
	}

	.form-subtitle {
		font-size: 0.88rem;
		color: var(--text-secondary);
		margin: 0;
		line-height: 1.4;
	}

	/* Error banner */
	.error-banner {
		display: flex;
		align-items: flex-start;
		gap: 10px;
		padding: 12px 14px;
		background: rgba(239, 68, 68, 0.09);
		border: 1px solid rgba(239, 68, 68, 0.3);
		border-radius: 8px;
		color: #fca5a5;
		font-size: 0.83rem;
		line-height: 1.4;
	}

	.error-banner :global(.err-icon) {
		flex-shrink: 0;
		color: #f87171;
		margin-top: 1px;
	}

	/* Form */
	.auth-form {
		display: flex;
		flex-direction: column;
		gap: 18px;
	}

	.field-group {
		display: flex;
		flex-direction: column;
		gap: 7px;
	}

	.label-row {
		display: flex;
		justify-content: space-between;
		align-items: center;
	}

	.field-label {
		font-family: var(--font-sans);
		font-size: 0.82rem;
		font-weight: 500;
		color: var(--text-secondary);
		letter-spacing: 0;
	}

	.forgot-link {
		font-size: 0.78rem;
		color: var(--color-lime);
		text-decoration: none;
		opacity: 0.85;
		transition: opacity 180ms;
	}

	.forgot-link:hover {
		opacity: 1;
		text-decoration: underline;
	}

	/* Input */
	.input-wrap {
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
		background: #0d0d13;
		border: 1px solid rgba(255, 255, 255, 0.1);
		color: var(--text-primary);
		padding: 12px 44px 12px 42px;
		border-radius: 8px;
		font-size: 0.88rem;
		font-family: var(--font-sans);
		transition: border-color 180ms, box-shadow 180ms;
		line-height: 1;
	}

	.auth-input:focus {
		outline: none;
		border-color: var(--color-lime);
		box-shadow: 0 0 0 3px rgba(212, 255, 0, 0.1);
	}

	.auth-input::placeholder {
		color: var(--text-muted);
	}

	.auth-input:disabled {
		opacity: 0.55;
		cursor: not-allowed;
	}

	.pw-toggle {
		position: absolute;
		right: 12px;
		background: transparent;
		border: none;
		color: var(--text-muted);
		cursor: pointer;
		display: flex;
		align-items: center;
		padding: 4px;
		border-radius: 4px;
		transition: color 180ms;
	}

	.pw-toggle:hover {
		color: var(--text-secondary);
	}

	/* Remember me */
	.remember-row {
		display: flex;
		align-items: center;
		gap: 10px;
		cursor: pointer;
		user-select: none;
	}

	.sr-only {
		position: absolute;
		opacity: 0;
		pointer-events: none;
		width: 1px;
		height: 1px;
	}

	.check-box {
		width: 17px;
		height: 17px;
		border: 1.5px solid rgba(255, 255, 255, 0.22);
		border-radius: 4px;
		background: transparent;
		display: inline-flex;
		align-items: center;
		justify-content: center;
		flex-shrink: 0;
		transition: background 180ms, border-color 180ms;
	}

	.check-box.checked {
		background: var(--color-lime);
		border-color: var(--color-lime);
	}

	.check-box.checked::after {
		content: '';
		width: 4px;
		height: 8px;
		border: 2px solid #050507;
		border-top: none;
		border-left: none;
		transform: rotate(45deg) translateY(-1px);
	}

	.remember-text {
		font-size: 0.82rem;
		color: var(--text-secondary);
	}

	/* Submit button */
	.submit-btn {
		display: flex;
		align-items: center;
		justify-content: center;
		gap: 8px;
		width: 100%;
		background: var(--color-lime);
		color: #050507;
		border: none;
		padding: 13px 20px;
		border-radius: 8px;
		font-family: var(--font-sans);
		font-size: 0.92rem;
		font-weight: 600;
		letter-spacing: 0.01em;
		cursor: pointer;
		transition: background 180ms, transform 180ms, box-shadow 180ms;
		margin-top: 4px;
	}

	.submit-btn:hover:not(:disabled) {
		background: var(--color-lime-hover);
		transform: translateY(-1px);
		box-shadow: 0 6px 24px rgba(212, 255, 0, 0.2);
	}

	.submit-btn:active:not(:disabled) {
		transform: translateY(0);
		box-shadow: none;
	}

	.submit-btn:disabled {
		opacity: 0.6;
		cursor: not-allowed;
	}

	.spinner {
		width: 15px;
		height: 15px;
		border: 2px solid rgba(5, 5, 7, 0.4);
		border-top-color: #050507;
		border-radius: 50%;
		animation: spin 0.75s linear infinite;
		flex-shrink: 0;
	}

	@keyframes spin {
		to { transform: rotate(360deg); }
	}

	/* Security note */
	.security-note {
		display: flex;
		align-items: center;
		gap: 7px;
		font-size: 0.72rem;
		color: var(--text-muted);
		justify-content: center;
		margin-top: -4px;
	}

	.security-note :global(.shield-icon) {
		color: var(--text-muted);
		flex-shrink: 0;
	}

	/* Switch prompt */
	.switch-prompt {
		text-align: center;
		font-size: 0.84rem;
		color: var(--text-secondary);
		margin: 0;
	}

	.switch-link {
		color: var(--color-lime);
		text-decoration: none;
		font-weight: 500;
		transition: opacity 180ms;
	}

	.switch-link:hover {
		opacity: 0.8;
		text-decoration: underline;
	}

	/* ═══════════════════════════════════════
	   RESPONSIVE
	═══════════════════════════════════════ */

	/* Desktop: show left panel */
	@media (min-width: 1024px) {
		.auth-left {
			display: flex;
		}
		.mobile-logo {
			display: none;
		}
	}

	/* Tablet: narrow left panel */
	@media (min-width: 768px) and (max-width: 1023px) {
		.auth-left {
			display: flex;
			width: 42%;
		}
		.left-inner {
			padding: 36px 32px;
		}
		.editorial-headline {
			font-size: 1.9rem;
		}
		.cinematic-visual {
			display: none;
		}
		.mobile-logo {
			display: none;
		}
	}

	/* Mobile: full width form */
	@media (max-width: 767px) {
		.auth-left {
			display: none;
		}
		.auth-right {
			padding: 32px 20px;
		}
		.form-panel {
			max-width: 100%;
		}
	}
</style>
