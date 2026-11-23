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
		ShieldCheck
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
		return '/workspace';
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
			errorMessage = 'You must agree to the Terms of Service and Privacy Policy.';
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
	<title>Create Account — FRAMORA</title>
	<meta name="description" content="Register your account for the FRAMORA AI video editing studio." />
</svelte:head>

<div class="auth-screen">
	<!-- Atmospheric background -->
	<div class="bg-atmosphere" aria-hidden="true">
		<div class="atm-radial atm-radial-1"></div>
		<div class="atm-radial atm-radial-2"></div>
	</div>

	<div class="auth-split">
		<!-- LEFT PANEL — Brand & editorial -->
		<div class="auth-left" aria-hidden="true">
			<div class="left-inner">
				<a href="/" class="left-logo-link" tabindex="-1">
					<Logo size="md" interactive={false} />
				</a>

				<div class="editorial-block">
					<h2 class="editorial-headline">Create without<br/>creative limits.</h2>
					<p class="editorial-desc">
						Join thousands of creators using FRAMORA to cut, caption, and
						publish AI-powered videos — faster than ever before.
					</p>
				</div>

				<!-- Abstract visual: film strip / feature cards -->
				<div class="feature-showcase">
					<div class="showcase-card">
						<div class="sc-icon">
							<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
								<polygon points="23 7 16 12 23 17 23 7"></polygon>
								<rect x="1" y="5" width="15" height="14" rx="2" ry="2"></rect>
							</svg>
						</div>
						<div class="sc-content">
							<div class="sc-title">AI Short Generation</div>
							<div class="sc-desc">Generate 3 optimized Shorts from any long-form video</div>
						</div>
					</div>
					<div class="showcase-card">
						<div class="sc-icon">
							<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
								<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"></path>
							</svg>
						</div>
						<div class="sc-content">
							<div class="sc-title">Smart Captions</div>
							<div class="sc-desc">Auto-transcribe and style captions with one click</div>
						</div>
					</div>
					<div class="showcase-card showcase-card-active">
						<div class="sc-icon">
							<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
								<polyline points="23 6 13.5 15.5 8.5 10.5 1 18"></polyline>
								<polyline points="17 6 23 6 23 12"></polyline>
							</svg>
						</div>
						<div class="sc-content">
							<div class="sc-title">Studio-Grade Export</div>
							<div class="sc-desc">Export 4K clips directly to any platform</div>
						</div>
					</div>
				</div>

				<div class="left-footer">
					<span>FRAMORA · AI Video Studio</span>
				</div>
			</div>
		</div>

		<!-- RIGHT PANEL — Form -->
		<div class="auth-right">
			<div class="form-panel">
				<!-- Mobile logo -->
				<div class="mobile-logo">
					<a href="/" aria-label="FRAMORA Home">
						<Logo size="md" interactive={true} />
					</a>
				</div>

				<div class="form-header">
					<h1 class="form-title">Create your account</h1>
					<p class="form-subtitle">Start your free studio — no credit card required.</p>
				</div>

				{#if errorMessage}
					<div class="error-banner" role="alert">
						<AlertCircle size={15} class="err-icon" />
						<span>{errorMessage}</span>
					</div>
				{/if}

				<form onsubmit={handleSubmit} class="auth-form" novalidate>
					<!-- Full Name -->
					<div class="field-group">
						<label for="fullName" class="field-label">
							Full name
							<span class="optional-tag">optional</span>
						</label>
						<div class="input-wrap">
							<span class="input-icon"><UserIcon size={16} /></span>
							<input
								id="fullName"
								type="text"
								bind:value={fullName}
								placeholder="Alex Vance"
								autocomplete="name"
								class="auth-input"
								disabled={isSubmitting}
							/>
						</div>
					</div>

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
							{#if password.length > 0}
								<span class="strength-label" style="color: {strength.color};">{strength.label}</span>
							{/if}
						</div>
						<div class="input-wrap">
							<span class="input-icon"><Lock size={16} /></span>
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

						<!-- Strength bar -->
						{#if password.length > 0}
							<div class="strength-bar-track" role="progressbar" aria-valuenow={strength.score} aria-valuemin={0} aria-valuemax={4} aria-label="Password strength">
								<div
									class="strength-bar-fill"
									style="width: {Math.max(12, (strength.score / 4) * 100)}%; background-color: {strength.color};"
								></div>
							</div>

							<!-- Compact inline checklist -->
							<div class="strength-checklist">
								<span class="sc-item" class:sc-met={strength.hasMinLength}>
									{#if strength.hasMinLength}<Check size={10} />{/if}
									8+ chars
								</span>
								<span class="sc-item" class:sc-met={strength.hasUppercase}>
									{#if strength.hasUppercase}<Check size={10} />{/if}
									Uppercase
								</span>
								<span class="sc-item" class:sc-met={strength.hasNumber}>
									{#if strength.hasNumber}<Check size={10} />{/if}
									Number
								</span>
								<span class="sc-item" class:sc-met={strength.hasSpecial}>
									{#if strength.hasSpecial}<Check size={10} />{/if}
									Symbol
								</span>
							</div>
						{/if}
					</div>

					<!-- Confirm Password -->
					<div class="field-group">
						<div class="label-row">
							<label for="confirmPassword" class="field-label">Confirm password</label>
							{#if passwordsMatch}
								<span class="match-status match-ok">
									<Check size={11} /> Match
								</span>
							{:else if hasConfirmMismatch}
								<span class="match-status match-err">Mismatch</span>
							{/if}
						</div>
						<div class="input-wrap">
							<span class="input-icon"><Lock size={16} /></span>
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
								class="pw-toggle"
								onclick={() => (showConfirmPassword = !showConfirmPassword)}
								aria-label={showConfirmPassword ? 'Hide confirm password' : 'Show confirm password'}
								tabindex="-1"
							>
								{#if showConfirmPassword}
									<EyeOff size={15} />
								{:else}
									<Eye size={15} />
								{/if}
							</button>
						</div>
					</div>

					<!-- Terms -->
					<label class="terms-row">
						<input type="checkbox" bind:checked={agreeTerms} disabled={isSubmitting} class="sr-only" />
						<span class="check-box" class:checked={agreeTerms}></span>
						<span class="terms-text">
							I agree to the
							<a href="/#specs" class="terms-link" target="_blank" rel="noopener">Terms of Service</a>
							and
							<a href="/#specs" class="terms-link" target="_blank" rel="noopener">Privacy Policy</a>.
						</span>
					</label>

					<!-- Submit -->
					<button type="submit" class="submit-btn" disabled={isSubmitting}>
						{#if isSubmitting}
							<span class="spinner"></span>
							<span>Creating account…</span>
						{:else}
							<span>Create Account</span>
							<ArrowRight size={16} />
						{/if}
					</button>
				</form>

				<!-- Security note -->
				<div class="security-note">
					<ShieldCheck size={13} class="shield-icon" />
					<span>Data isolated · Encrypted storage · No spam</span>
				</div>

				<!-- Switch prompt -->
				<p class="switch-prompt">
					Already have an account?
					<a href="/login{page.url.search}" class="switch-link">Sign in →</a>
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
		background: radial-gradient(circle, rgba(100, 80, 200, 0.055) 0%, transparent 70%);
		top: -150px;
		left: -100px;
	}

	.atm-radial-2 {
		width: 500px;
		height: 500px;
		background: radial-gradient(circle, rgba(212, 255, 0, 0.04) 0%, transparent 70%);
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
		display: none;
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

	/* Feature showcase cards */
	.feature-showcase {
		margin-top: 40px;
		display: flex;
		flex-direction: column;
		gap: 10px;
	}

	.showcase-card {
		display: flex;
		align-items: flex-start;
		gap: 14px;
		padding: 14px 16px;
		background: rgba(255, 255, 255, 0.025);
		border: 1px solid rgba(255, 255, 255, 0.07);
		border-radius: 10px;
		transition: background 200ms;
	}

	.showcase-card-active {
		background: rgba(212, 255, 0, 0.05);
		border-color: rgba(212, 255, 0, 0.18);
	}

	.sc-icon {
		width: 36px;
		height: 36px;
		border-radius: 8px;
		background: rgba(255, 255, 255, 0.05);
		border: 1px solid rgba(255, 255, 255, 0.08);
		display: flex;
		align-items: center;
		justify-content: center;
		color: var(--text-secondary);
		flex-shrink: 0;
	}

	.showcase-card-active .sc-icon {
		background: rgba(212, 255, 0, 0.08);
		border-color: rgba(212, 255, 0, 0.2);
		color: var(--color-lime);
	}

	.sc-content {
		display: flex;
		flex-direction: column;
		gap: 3px;
	}

	.sc-title {
		font-size: 0.85rem;
		font-weight: 600;
		color: var(--text-primary);
	}

	.sc-desc {
		font-size: 0.75rem;
		color: var(--text-muted);
		line-height: 1.4;
	}

	.left-footer {
		margin-top: auto;
		padding-top: 24px;
		font-size: 0.72rem;
		color: var(--text-muted);
		letter-spacing: 0.04em;
	}

	/* ═══════════════════════════════════════
	   RIGHT PANEL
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
		gap: 20px;
	}

	.mobile-logo {
		display: flex;
		margin-bottom: 4px;
	}

	.mobile-logo a {
		display: inline-flex;
		text-decoration: none;
	}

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
		gap: 16px;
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
		display: flex;
		align-items: center;
		gap: 6px;
	}

	.optional-tag {
		font-size: 0.7rem;
		font-weight: 400;
		color: var(--text-muted);
	}

	.strength-label {
		font-size: 0.75rem;
		font-weight: 600;
		transition: color 200ms;
	}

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

	.auth-input.input-error {
		border-color: #ef4444;
		box-shadow: 0 0 0 3px rgba(239, 68, 68, 0.08);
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

	/* Strength bar */
	.strength-bar-track {
		width: 100%;
		height: 3px;
		background: rgba(255, 255, 255, 0.07);
		border-radius: 2px;
		overflow: hidden;
	}

	.strength-bar-fill {
		height: 100%;
		border-radius: 2px;
		transition: width 250ms ease, background-color 250ms ease;
	}

	/* Strength checklist */
	.strength-checklist {
		display: flex;
		gap: 10px;
		flex-wrap: wrap;
	}

	.sc-item {
		display: inline-flex;
		align-items: center;
		gap: 4px;
		font-size: 0.72rem;
		color: var(--text-muted);
		transition: color 180ms;
	}

	.sc-item.sc-met {
		color: var(--color-lime);
	}

	/* Match status */
	.match-status {
		font-size: 0.72rem;
		font-weight: 600;
		display: inline-flex;
		align-items: center;
		gap: 3px;
	}

	.match-ok {
		color: var(--color-lime);
	}

	.match-err {
		color: #ef4444;
	}

	/* Terms */
	.terms-row {
		display: flex;
		align-items: flex-start;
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
		margin-top: 1px;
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

	.terms-text {
		font-size: 0.8rem;
		color: var(--text-secondary);
		line-height: 1.5;
	}

	.terms-link {
		color: var(--color-lime);
		text-decoration: underline;
		text-underline-offset: 2px;
		opacity: 0.9;
	}

	.terms-link:hover {
		opacity: 1;
	}

	/* Submit */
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
		margin-top: 2px;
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
	@media (min-width: 1024px) {
		.auth-left {
			display: flex;
		}
		.mobile-logo {
			display: none;
		}
	}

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
		.feature-showcase {
			display: none;
		}
		.mobile-logo {
			display: none;
		}
	}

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
