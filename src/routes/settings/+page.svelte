<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { auth } from '$lib/stores/authStore.svelte';
	import WorkspaceHeader from '$lib/components/workspace/WorkspaceHeader.svelte';
	import {
		User as UserIcon,
		ShieldCheck,
		Sliders,
		HardDrive,
		AlertTriangle,
		Check,
		Save,
		Eye,
		EyeOff,
		KeyRound,
		LogOut,
		RefreshCw,
		CheckCircle2,
		Layers,
		Film,
		Lock,
		Sparkles
	} from 'lucide-svelte';
	import type { UserPreferences } from '$lib/types/auth';

	type SettingsTab = 'profile' | 'security' | 'preferences' | 'storage' | 'danger';

	let activeTab = $state<SettingsTab>('profile');

	// Profile Form State
	let studioName = $state(auth.user?.full_name || '');
	let studioHandle = $state(auth.user?.preferences_json?.studio_handle || '');
	let bio = $state(auth.user?.preferences_json?.bio || '');
	let isSavingProfile = $state(false);
	let profileSuccessMsg = $state<string | null>(null);
	let profileErrorMsg = $state<string | null>(null);

	// Security Form State
	let currentPassword = $state('');
	let newPassword = $state('');
	let confirmPassword = $state('');
	let showCurrentPass = $state(false);
	let showNewPass = $state(false);
	let isChangingPassword = $state(false);
	let passwordSuccessMsg = $state<string | null>(null);
	let passwordErrorMsg = $state<string | null>(null);

	// Revoke Sessions State
	let isRevokingSessions = $state(false);
	let sessionRevokeMsg = $state<string | null>(null);

	// Preferences State
	let prefs = $state<UserPreferences>({
		default_aspect_ratio: '16:9',
		default_fps: 30,
		preferred_preview_quality: '720p',
		default_export_preset: 'h264_high',
		snap_to_grid: true,
		auto_save_interval_sec: 30
	});
	let isSavingPrefs = $state(false);
	let prefsSuccessMsg = $state<string | null>(null);
	let prefsErrorMsg = $state<string | null>(null);

	// Storage State
	let isRefreshingStorage = $state(false);

	// Danger Zone State
	let deletePassword = $state('');
	let deleteConfirmPhrase = $state('');
	let isDeletingAccount = $state(false);
	let deleteErrorMsg = $state<string | null>(null);

	// Password strength calculation
	let passStrength = $derived.by(() => {
		const p = newPassword;
		if (!p) return { score: 0, label: 'None', color: '#4b5563' };
		let score = 0;
		if (p.length >= 8) score++;
		if (/[A-Z]/.test(p) && /[a-z]/.test(p)) score++;
		if (/\d/.test(p)) score++;
		if (/[^A-Za-z0-9]/.test(p)) score++;

		if (score <= 1) return { score: 1, label: 'Weak', color: '#ef4444' };
		if (score === 2) return { score: 2, label: 'Fair', color: '#f59e0b' };
		if (score === 3) return { score: 3, label: 'Strong', color: '#10b981' };
		return { score: 4, label: 'Optimal', color: '#D4FF00' };
	});

	let storagePercent = $derived.by(() => {
		if (!auth.storageMetrics || !auth.storageMetrics.total_quota_bytes) {
			if (!auth.user || !auth.user.storage_quota_bytes) return 0;
			return Math.min(100, Math.round((auth.user.used_storage_bytes / auth.user.storage_quota_bytes) * 100));
		}
		return auth.storageMetrics.percent_used;
	});

	function formatBytes(bytes: number): string {
		if (bytes === 0) return '0 B';
		const mb = bytes / (1024 * 1024);
		if (mb >= 1024) {
			return `${(mb / 1024).toFixed(2)} GB`;
		}
		return `${mb.toFixed(1)} MB`;
	}

	onMount(async () => {
		await auth.init();
		if (!auth.isAuthenticated) {
			goto('/login?redirect=/settings');
			return;
		}

		// Pre-populate fields
		if (auth.user) {
			studioName = auth.user.full_name || '';
			studioHandle = auth.user.preferences_json?.studio_handle || '';
			bio = auth.user.preferences_json?.bio || '';
		}

		// Load security and preferences asynchronously
		auth.loadSecurityInfo().catch(() => {});
		auth.loadAuthoritativeStorage().catch(() => {});
		const loadedPrefs = await auth.loadPreferences();
		if (loadedPrefs) {
			prefs = { ...prefs, ...loadedPrefs };
		}
	});

	async function handleSaveProfile() {
		isSavingProfile = true;
		profileSuccessMsg = null;
		profileErrorMsg = null;

		try {
			await auth.updateProfile({
				full_name: studioName,
				studio_handle: studioHandle.replace(/^@/, '').trim(),
				bio
			});
			profileSuccessMsg = 'Studio profile updated successfully.';
			setTimeout(() => {
				profileSuccessMsg = null;
			}, 3000);
		} catch (err: any) {
			profileErrorMsg = err?.message || 'Failed to update studio profile.';
		} finally {
			isSavingProfile = false;
		}
	}

	async function handleChangePassword() {
		if (newPassword !== confirmPassword) {
			passwordErrorMsg = 'New passwords do not match.';
			return;
		}
		if (newPassword.length < 8) {
			passwordErrorMsg = 'New password must be at least 8 characters long.';
			return;
		}

		isChangingPassword = true;
		passwordSuccessMsg = null;
		passwordErrorMsg = null;

		try {
			const msg = await auth.changePassword({
				current_password: currentPassword,
				new_password: newPassword
			});
			passwordSuccessMsg = msg;
			currentPassword = '';
			newPassword = '';
			confirmPassword = '';
			setTimeout(() => {
				passwordSuccessMsg = null;
			}, 4000);
		} catch (err: any) {
			passwordErrorMsg = err?.message || 'Failed to change password.';
		} finally {
			isChangingPassword = false;
		}
	}

	async function handleRevokeAllSessions() {
		if (!confirm('This will immediately terminate all active sessions on other computers and mobile devices. Proceed?')) {
			return;
		}

		isRevokingSessions = true;
		sessionRevokeMsg = null;
		try {
			const msg = await auth.revokeAllSessions();
			sessionRevokeMsg = msg;
			setTimeout(() => {
				sessionRevokeMsg = null;
			}, 4000);
		} catch (err: any) {
			alert(err?.message || 'Failed to revoke sessions.');
		} finally {
			isRevokingSessions = false;
		}
	}

	async function handleSavePreferences() {
		isSavingPrefs = true;
		prefsSuccessMsg = null;
		prefsErrorMsg = null;

		try {
			await auth.savePreferences(prefs);
			prefsSuccessMsg = 'Studio and editor defaults persisted.';
			setTimeout(() => {
				prefsSuccessMsg = null;
			}, 3000);
		} catch (err: any) {
			prefsErrorMsg = err?.message || 'Failed to save preferences.';
		} finally {
			isSavingPrefs = false;
		}
	}

	async function handleRefreshStorage() {
		isRefreshingStorage = true;
		try {
			await auth.loadAuthoritativeStorage();
		} finally {
			isRefreshingStorage = false;
		}
	}

	async function handleDeleteAccount() {
		if (deleteConfirmPhrase.trim() !== 'DELETE MY STUDIO ACCOUNT') {
			deleteErrorMsg = 'Please type "DELETE MY STUDIO ACCOUNT" in uppercase to confirm.';
			return;
		}
		if (!deletePassword) {
			deleteErrorMsg = 'Please enter your current account password.';
			return;
		}

		isDeletingAccount = true;
		deleteErrorMsg = null;

		try {
			await auth.deleteAccount({
				current_password: deletePassword,
				confirmation_text: deleteConfirmPhrase
			});
			goto('/login?deleted=true');
		} catch (err: any) {
			deleteErrorMsg = err?.message || 'Account deactivation failed.';
			isDeletingAccount = false;
		}
	}
</script>

<svelte:head>
	<title>Studio Account Settings — FRAMORA</title>
</svelte:head>

<div class="settings-page">
	<WorkspaceHeader />

	<main class="settings-content">
		<div class="settings-container">
			<!-- Header Banner -->
			<header class="settings-header">
				<div class="header-titles">
					<div class="header-badge">
						<Sparkles size={13} class="text-lime" />
						<span>Studio Administration</span>
					</div>
					<h1 class="settings-title">Studio & Account Settings</h1>
					<p class="settings-subtitle">
						Manage studio identity, Argon2id security credentials, editor defaults, and authoritative storage quotas.
					</p>
				</div>
			</header>

			<!-- Settings Layout Grid -->
			<div class="settings-grid">
				<!-- Navigation Sidebar -->
				<aside class="settings-nav">
					<button
						type="button"
						class="nav-tab"
						class:active={activeTab === 'profile'}
						onclick={() => (activeTab = 'profile')}
					>
						<UserIcon size={16} />
						<span>Studio Profile</span>
					</button>

					<button
						type="button"
						class="nav-tab"
						class:active={activeTab === 'security'}
						onclick={() => (activeTab = 'security')}
					>
						<ShieldCheck size={16} />
						<span>Security & Access</span>
					</button>

					<button
						type="button"
						class="nav-tab"
						class:active={activeTab === 'preferences'}
						onclick={() => (activeTab = 'preferences')}
					>
						<Sliders size={16} />
						<span>Editor Defaults</span>
					</button>

					<button
						type="button"
						class="nav-tab"
						class:active={activeTab === 'storage'}
						onclick={() => (activeTab = 'storage')}
					>
						<HardDrive size={16} />
						<span>Storage & Quota</span>
					</button>

					<div class="nav-divider"></div>

					<button
						type="button"
						class="nav-tab danger"
						class:active={activeTab === 'danger'}
						onclick={() => (activeTab = 'danger')}
					>
						<AlertTriangle size={16} />
						<span>Deactivation</span>
					</button>
				</aside>

				<!-- Main Settings Panel -->
				<div class="settings-panel">
					<!-- Tab 1: Studio Profile -->
					{#if activeTab === 'profile'}
						<div class="panel-card">
							<div class="card-header">
								<h2 class="card-title">Studio Identity</h2>
								<p class="card-desc">Your public creative identity and registered account email.</p>
							</div>

							{#if profileSuccessMsg}
								<div class="alert-success">
									<CheckCircle2 size={16} />
									<span>{profileSuccessMsg}</span>
								</div>
							{/if}
							{#if profileErrorMsg}
								<div class="alert-error">
									<AlertTriangle size={16} />
									<span>{profileErrorMsg}</span>
								</div>
							{/if}

							<form
								class="settings-form"
								onsubmit={(e) => {
									e.preventDefault();
									handleSaveProfile();
								}}
							>
								<!-- Avatar Header -->
								<div class="profile-hero">
									<div class="avatar-large">{auth.userInitials}</div>
									<div class="avatar-meta">
										<div class="avatar-name">{studioName || 'Studio Creator'}</div>
										<span class="avatar-badge">Active Studio Tier</span>
									</div>
								</div>

								<div class="form-group">
									<label for="studioName" class="form-label">Creator / Studio Name</label>
									<input
										id="studioName"
										type="text"
										class="form-input"
										bind:value={studioName}
										placeholder="e.g. Apex Cinema Post"
										required
									/>
									<span class="field-hint">Displayed on project versions, shared links, and renders.</span>
								</div>

								<div class="form-group">
									<label for="studioHandle" class="form-label">Studio Handle</label>
									<div class="input-prefix-wrapper">
										<span class="prefix">@</span>
										<input
											id="studioHandle"
											type="text"
											class="form-input with-prefix"
											bind:value={studioHandle}
											placeholder="apex-cinema"
										/>
									</div>
									<span class="field-hint">Unique alphanumeric identifier for studio workspaces.</span>
								</div>

								<div class="form-group">
									<label for="studioBio" class="form-label">Studio Bio / Tagline</label>
									<textarea
										id="studioBio"
										rows={3}
										class="form-textarea"
										bind:value={bio}
										placeholder="Cinematic video production and AI-assisted editorial workflows."
									></textarea>
								</div>

								<div class="form-group email-group">
									<label for="accountEmail" class="form-label">Registered Studio Email</label>
									<div class="email-display-row">
										<input
											id="accountEmail"
											type="email"
											class="form-input readonly"
											value={auth.user?.email || ''}
											readonly
										/>
										<span class="verified-pill">
											<Check size={12} />
											<span>Verified</span>
										</span>
									</div>
									<span class="field-hint">
										To safeguard video assets from unauthorized transfers, primary email modifications require security verification.
									</span>
								</div>

								<div class="form-actions">
									<button type="submit" class="primary-btn" disabled={isSavingProfile}>
										{#if isSavingProfile}
											<div class="spinner"></div>
											<span>Saving Profile…</span>
										{:else}
											<Save size={15} />
											<span>Save Studio Profile</span>
										{/if}
									</button>
								</div>
							</form>
						</div>
					{/if}

					<!-- Tab 2: Security & Access -->
					{#if activeTab === 'security'}
						<div class="panel-card">
							<div class="card-header">
								<h2 class="card-title">Security & Credentials</h2>
								<p class="card-desc">Manage your password, session tokens, and enterprise authentication standards.</p>
							</div>

							{#if passwordSuccessMsg}
								<div class="alert-success">
									<CheckCircle2 size={16} />
									<span>{passwordSuccessMsg}</span>
								</div>
							{/if}
							{#if passwordErrorMsg}
								<div class="alert-error">
									<AlertTriangle size={16} />
									<span>{passwordErrorMsg}</span>
								</div>
							{/if}
							{#if sessionRevokeMsg}
								<div class="alert-success">
									<CheckCircle2 size={16} />
									<span>{sessionRevokeMsg}</span>
								</div>
							{/if}

							<!-- Password Change Form -->
							<form
								class="settings-form"
								onsubmit={(e) => {
									e.preventDefault();
									handleChangePassword();
								}}
							>
								<div class="form-group">
									<label for="currentPassword" class="form-label">Current Password</label>
									<div class="password-wrapper">
										<input
											id="currentPassword"
											type={showCurrentPass ? 'text' : 'password'}
											class="form-input"
											bind:value={currentPassword}
											placeholder="••••••••••••"
											required
										/>
										<button
											type="button"
											class="pass-toggle"
											onclick={() => (showCurrentPass = !showCurrentPass)}
											aria-label="Toggle password visibility"
										>
											{#if showCurrentPass}<EyeOff size={16} />{:else}<Eye size={16} />{/if}
										</button>
									</div>
								</div>

								<div class="form-group">
									<label for="newPassword" class="form-label">New Password</label>
									<div class="password-wrapper">
										<input
											id="newPassword"
											type={showNewPass ? 'text' : 'password'}
											class="form-input"
											bind:value={newPassword}
											placeholder="Minimum 8 characters"
											required
										/>
										<button
											type="button"
											class="pass-toggle"
											onclick={() => (showNewPass = !showNewPass)}
											aria-label="Toggle password visibility"
										>
											{#if showNewPass}<EyeOff size={16} />{:else}<Eye size={16} />{/if}
										</button>
									</div>

									{#if newPassword}
										<div class="strength-meter">
											<div class="meter-bar">
												<div
													class="meter-fill"
													style="width: {(passStrength.score / 4) * 100}%; background: {passStrength.color};"
												></div>
											</div>
											<span class="meter-text" style="color: {passStrength.color};">
												{passStrength.label} Password
											</span>
										</div>
									{/if}
								</div>

								<div class="form-group">
									<label for="confirmPassword" class="form-label">Confirm New Password</label>
									<input
										id="confirmPassword"
										type="password"
										class="form-input"
										bind:value={confirmPassword}
										placeholder="Re-enter new password"
										required
									/>
								</div>

								<div class="form-actions">
									<button type="submit" class="primary-btn" disabled={isChangingPassword || !currentPassword || !newPassword}>
										{#if isChangingPassword}
											<div class="spinner"></div>
											<span>Updating Password…</span>
										{:else}
											<KeyRound size={15} />
											<span>Update Password</span>
										{/if}
									</button>
								</div>
							</form>

							<!-- Active Sessions & Security Telemetry -->
							<div class="sub-card">
								<div class="sub-card-header">
									<div class="sub-card-title-row">
										<Lock size={16} class="text-lime" />
										<h3 class="sub-title">Session Management</h3>
									</div>
									<button
										type="button"
										class="secondary-btn"
										onclick={handleRevokeAllSessions}
										disabled={isRevokingSessions}
									>
										<LogOut size={14} />
										<span>{isRevokingSessions ? 'Revoking…' : 'Sign Out All Other Devices'}</span>
									</button>
								</div>
								<p class="sub-desc">
									Currently, your account has <strong>{auth.security?.active_sessions_count || 1} active session(s)</strong>.
									Revoking sessions immediately destroys all existing refresh tokens across secondary browsers and workstations.
								</p>

								<div class="security-affirmation">
									<div class="affirmation-title">FRAMORA Enterprise Security Stack</div>
									<div class="affirmation-grid">
										<div class="aff-item">
											<Check size={14} class="text-lime" />
											<span>Argon2id Memory-Hard Credential Hashing</span>
										</div>
										<div class="aff-item">
											<Check size={14} class="text-lime" />
											<span>Single-Use Refresh Token Rotation</span>
										</div>
										<div class="aff-item">
											<Check size={14} class="text-lime" />
											<span>Replay Attack Detection & Family Revocation</span>
										</div>
										<div class="aff-item">
											<Check size={14} class="text-lime" />
											<span>HttpOnly SameSite=Lax Secure Cookie Isolation</span>
										</div>
									</div>
								</div>
							</div>
						</div>
					{/if}

					<!-- Tab 3: Editor Defaults & Preferences -->
					{#if activeTab === 'preferences'}
						<div class="panel-card">
							<div class="card-header">
								<h2 class="card-title">Editor & Studio Defaults</h2>
								<p class="card-desc">Persisted studio defaults applied automatically whenever you create projects or open the video editor.</p>
							</div>

							{#if prefsSuccessMsg}
								<div class="alert-success">
									<CheckCircle2 size={16} />
									<span>{prefsSuccessMsg}</span>
								</div>
							{/if}
							{#if prefsErrorMsg}
								<div class="alert-error">
									<AlertTriangle size={16} />
									<span>{prefsErrorMsg}</span>
								</div>
							{/if}

							<form
								class="settings-form"
								onsubmit={(e) => {
									e.preventDefault();
									handleSavePreferences();
								}}
							>
								<!-- Aspect Ratio Selection -->
								<div class="pref-group">
									<div class="pref-label">Default Project Aspect Ratio</div>
									<span class="pref-desc">Canvas resolution applied to new timelines and sequence monitors.</span>
									<div class="ratio-options-grid">
										{#each [
											{ id: '16:9', label: '16:9 Cinema', dims: '1920 × 1080', desc: 'YouTube / Desktop' },
											{ id: '9:16', label: '9:16 Vertical', dims: '1080 × 1920', desc: 'Reels / Shorts / TikTok' },
											{ id: '1:1', label: '1:1 Square', dims: '1080 × 1080', desc: 'Instagram Grid / Feed' },
											{ id: '4:5', label: '4:5 Portrait', dims: '1080 × 1350', desc: 'Social Portrait' },
											{ id: '21:9', label: '21:9 Ultrawide', dims: '2560 × 1080', desc: 'Anamorphic Cinema' }
										] as opt}
											<button
												type="button"
												class="ratio-card"
												class:selected={prefs.default_aspect_ratio === opt.id}
												onclick={() => (prefs.default_aspect_ratio = opt.id)}
											>
												<div class="ratio-header">
													<span class="ratio-name">{opt.label}</span>
													{#if prefs.default_aspect_ratio === opt.id}
														<Check size={14} class="text-lime" />
													{/if}
												</div>
												<span class="ratio-dims">{opt.dims}</span>
												<span class="ratio-desc">{opt.desc}</span>
											</button>
										{/each}
									</div>
								</div>

								<!-- Frame Rate Selection -->
								<div class="pref-group">
									<div class="pref-label">Default Frame Rate (FPS)</div>
									<span class="pref-desc">Standard timebase precision for audio/video synchronization.</span>
									<div class="pill-group">
										{#each [
											{ fps: 24, label: '24 FPS — Cinematic Master' },
											{ fps: 30, label: '30 FPS — Standard Broadcast' },
											{ fps: 60, label: '60 FPS — High Frame Rate' }
										] as opt}
											<button
												type="button"
												class="pill-btn"
												class:selected={prefs.default_fps === opt.fps}
												onclick={() => (prefs.default_fps = opt.fps)}
											>
												{opt.label}
											</button>
										{/each}
									</div>
								</div>

								<!-- Preview Quality -->
								<div class="pref-group">
									<div class="pref-label">Preferred Preview Monitor Quality</div>
									<span class="pref-desc">Lower preview quality optimizes real-time playback on resource-constrained devices.</span>
									<div class="pill-group">
										{#each [
											{ id: '1080p', label: 'Full Resolution (1080p)' },
											{ id: '720p', label: 'Half Scale (720p — Recommended)' },
											{ id: '540p', label: 'Quarter Scale (540p)' },
											{ id: '360p', label: 'High Speed (360p)' }
										] as opt}
											<button
												type="button"
												class="pill-btn"
												class:selected={prefs.preferred_preview_quality === opt.id}
												onclick={() => (prefs.preferred_preview_quality = opt.id)}
											>
												{opt.label}
											</button>
										{/each}
									</div>
								</div>

								<!-- Default Export Preset -->
								<div class="pref-group">
									<div class="pref-label">Default Export Preset</div>
									<span class="pref-desc">Preferred transcode container when rendering final sequences in the Export Center.</span>
									<div class="pill-group">
										{#each [
											{ id: 'h264_high', label: 'H.264 High Profile (Master Quality)' },
											{ id: 'h264_fast', label: 'H.264 Fast (Web Distribution)' },
											{ id: 'prores', label: 'Apple ProRes 422 HQ (Broadcast)' }
										] as opt}
											<button
												type="button"
												class="pill-btn"
												class:selected={prefs.default_export_preset === opt.id}
												onclick={() => (prefs.default_export_preset = opt.id)}
											>
												{opt.label}
											</button>
										{/each}
									</div>
								</div>

								<!-- Timeline Snapping Toggle -->
								<div class="pref-row-toggle">
									<div class="toggle-meta">
										<span class="toggle-title">Magnetic Clip Snapping</span>
										<span class="toggle-desc">Automatically snap clip heads and tails to neighboring playhead margins and clip boundaries.</span>
									</div>
									<button
										type="button"
										class="switch-btn"
										class:active={prefs.snap_to_grid}
										onclick={() => (prefs.snap_to_grid = !prefs.snap_to_grid)}
										role="switch"
										aria-checked={prefs.snap_to_grid}
										aria-label="Toggle magnetic clip snapping"
									>
										<div class="switch-thumb"></div>
									</button>
								</div>

								<div class="form-actions">
									<button type="submit" class="primary-btn" disabled={isSavingPrefs}>
										{#if isSavingPrefs}
											<div class="spinner"></div>
											<span>Saving Defaults…</span>
										{:else}
											<Save size={15} />
											<span>Save Studio Defaults</span>
										{/if}
									</button>
								</div>
							</form>
						</div>
					{/if}

					<!-- Tab 4: Storage & Quota -->
					{#if activeTab === 'storage'}
						<div class="panel-card">
							<div class="card-header">
								<div class="header-action-row">
									<div>
										<h2 class="card-title">Storage Utilization & Quotas</h2>
										<p class="card-desc">Live authoritative metrics calculated directly from SQLite NVMe media stores.</p>
									</div>
									<button
										type="button"
										class="refresh-btn"
										onclick={handleRefreshStorage}
										disabled={isRefreshingStorage}
									>
										<RefreshCw size={14} class={isRefreshingStorage ? 'spinning' : ''} />
										<span>Refresh Telemetry</span>
									</button>
								</div>
							</div>

							<!-- Big Storage Gauge Card -->
							<div class="storage-gauge-card">
								<div class="gauge-top">
									<div class="gauge-stat">
										<span class="gauge-num">{auth.storageMetrics ? formatBytes(auth.storageMetrics.total_used_bytes) : auth.storageUsedFormatted}</span>
										<span class="gauge-total">of {auth.storageMetrics ? formatBytes(auth.storageMetrics.total_quota_bytes) : auth.storageQuotaFormatted} Used</span>
									</div>
									<div class="gauge-percent-badge">{storagePercent}% Capacity</div>
								</div>

								<!-- Multi-Segment Visual Bar -->
								<div class="multi-bar">
									<div
										class="bar-segment asset-seg"
										style="width: {auth.storageMetrics ? Math.min(100, (auth.storageMetrics.used_asset_bytes / auth.storageMetrics.total_quota_bytes) * 100) : storagePercent}%;"
										title="Media Assets: {auth.storageMetrics ? formatBytes(auth.storageMetrics.used_asset_bytes) : '0 MB'}"
									></div>
									<div
										class="bar-segment render-seg"
										style="width: {auth.storageMetrics ? Math.min(100, (auth.storageMetrics.used_render_bytes / auth.storageMetrics.total_quota_bytes) * 100) : 0}%;"
										title="Renders: {auth.storageMetrics ? formatBytes(auth.storageMetrics.used_render_bytes) : '0 MB'}"
									></div>
								</div>

								<div class="gauge-legend">
									<div class="legend-item">
										<span class="legend-dot asset-dot"></span>
										<span>Source Media Assets ({auth.storageMetrics ? formatBytes(auth.storageMetrics.used_asset_bytes) : '0 MB'})</span>
									</div>
									<div class="legend-item">
										<span class="legend-dot render-dot"></span>
										<span>Exported Video Renders ({auth.storageMetrics ? formatBytes(auth.storageMetrics.used_render_bytes) : '0 MB'})</span>
									</div>
									<div class="legend-item">
										<span class="legend-dot free-dot"></span>
										<span>Available Headroom ({auth.storageMetrics ? formatBytes(auth.storageMetrics.available_bytes) : '5.0 GB'})</span>
									</div>
								</div>
							</div>

							<!-- Metric Stats Breakdown -->
							<div class="stats-metric-grid">
								<div class="stat-box">
									<div class="stat-icon-wrap">
										<Film size={18} class="text-sky" />
									</div>
									<div class="stat-body">
										<span class="stat-label">Ingested Media Assets</span>
										<span class="stat-val">{auth.storageMetrics?.asset_count || 0} Assets</span>
										<span class="stat-sub">{auth.storageMetrics ? formatBytes(auth.storageMetrics.used_asset_bytes) : '0 MB'}</span>
									</div>
								</div>

								<div class="stat-box">
									<div class="stat-icon-wrap">
										<Layers size={18} class="text-violet" />
									</div>
									<div class="stat-body">
										<span class="stat-label">Export Center Renders</span>
										<span class="stat-val">{auth.storageMetrics?.render_count || 0} Finished Renders</span>
										<span class="stat-sub">{auth.storageMetrics ? formatBytes(auth.storageMetrics.used_render_bytes) : '0 MB'}</span>
									</div>
								</div>

								<div class="stat-box">
									<div class="stat-icon-wrap">
										<HardDrive size={18} class="text-lime" />
									</div>
									<div class="stat-body">
										<span class="stat-label">Total Allocated Quota</span>
										<span class="stat-val">{auth.storageMetrics ? formatBytes(auth.storageMetrics.total_quota_bytes) : '5.00 GB'}</span>
										<span class="stat-sub">Enterprise NVMe Provision</span>
									</div>
								</div>
							</div>
						</div>
					{/if}

					<!-- Tab 5: Danger Zone -->
					{#if activeTab === 'danger'}
						<div class="panel-card danger-zone-card">
							<div class="card-header">
								<div class="danger-header-row">
									<AlertTriangle size={20} class="text-rose" />
									<div>
										<h2 class="card-title text-rose">Studio Deactivation</h2>
										<p class="card-desc">Safely terminate active workspaces, destroy session tokens, and decommission studio access.</p>
									</div>
								</div>
							</div>

							{#if deleteErrorMsg}
								<div class="alert-error">
									<AlertTriangle size={16} />
									<span>{deleteErrorMsg}</span>
								</div>
							{/if}

							<div class="danger-warning-box">
								<h3 class="dw-title">Please review the irreversible consequences of deactivation:</h3>
								<ul class="dw-list">
									<li>All active editing project sequences and timelines will be archived and soft-deleted.</li>
									<li>Uploaded source media and proxies will be disassociated from active workspaces.</li>
									<li>All JWT access and refresh token sessions across all devices will be revoked immediately.</li>
									<li>You will no longer be able to authenticate or download completed exports.</li>
								</ul>
							</div>

							<form
								class="settings-form"
								onsubmit={(e) => {
									e.preventDefault();
									handleDeleteAccount();
								}}
							>
								<div class="form-group">
									<label for="deletePass" class="form-label">Account Password</label>
									<input
										id="deletePass"
										type="password"
										class="form-input"
										bind:value={deletePassword}
										placeholder="Confirm with your account password"
										required
									/>
								</div>

								<div class="form-group">
									<label for="deletePhrase" class="form-label">
										Confirmation Phrase (Type exactly <code>DELETE MY STUDIO ACCOUNT</code>)
									</label>
									<input
										id="deletePhrase"
										type="text"
										class="form-input text-rose"
										bind:value={deleteConfirmPhrase}
										placeholder="DELETE MY STUDIO ACCOUNT"
										required
									/>
								</div>

								<div class="form-actions">
									<button
										type="submit"
										class="danger-btn"
										disabled={isDeletingAccount || deleteConfirmPhrase.trim() !== 'DELETE MY STUDIO ACCOUNT' || !deletePassword}
									>
										{#if isDeletingAccount}
											<div class="spinner"></div>
											<span>Deactivating Studio…</span>
										{:else}
											<AlertTriangle size={15} />
											<span>Permanently Deactivate Studio</span>
										{/if}
									</button>
								</div>
							</form>
						</div>
					{/if}
				</div>
			</div>
		</div>
	</main>
</div>

<style>
	:global(:root) {
		--bg-obsidian: #0b0c0e;
		--bg-surface: #121316;
		--bg-elevated: #181a1f;
		--border-subtle: #1e2229;
		--border-accent: #2c323d;
		--text-primary: #f3f4f6;
		--text-secondary: #9ca3af;
		--text-muted: #6b7280;
		--brand-lime: #d4ff00;
	}

	.settings-page {
		min-height: 100vh;
		background: var(--bg-obsidian);
		color: var(--text-primary);
		font-family: 'Plus Jakarta Sans', system-ui, sans-serif;
		display: flex;
		flex-direction: column;
	}

	.settings-content {
		flex: 1;
		padding: 36px 24px 64px;
	}

	.settings-container {
		max-width: 1100px;
		margin: 0 auto;
		display: flex;
		flex-direction: column;
		gap: 28px;
	}

	/* Header */
	.settings-header {
		display: flex;
		flex-direction: column;
		gap: 6px;
	}

	.header-badge {
		display: inline-flex;
		align-items: center;
		gap: 6px;
		font-size: 11px;
		text-transform: uppercase;
		letter-spacing: 0.08em;
		font-weight: 700;
		color: var(--brand-lime);
		background: rgba(212, 255, 0, 0.08);
		border: 1px solid rgba(212, 255, 0, 0.2);
		padding: 3px 10px;
		border-radius: 999px;
		width: fit-content;
		margin-bottom: 4px;
	}

	.settings-title {
		font-size: 26px;
		font-weight: 700;
		letter-spacing: -0.02em;
		margin: 0;
	}

	.settings-subtitle {
		font-size: 14px;
		color: var(--text-secondary);
		margin: 0;
		max-width: 650px;
		line-height: 1.5;
	}

	/* Grid Layout */
	.settings-grid {
		display: grid;
		grid-template-columns: 240px 1fr;
		gap: 32px;
		align-items: start;
	}

	/* Navigation Sidebar */
	.settings-nav {
		background: var(--bg-surface);
		border: 1px solid var(--border-subtle);
		border-radius: 12px;
		padding: 10px;
		display: flex;
		flex-direction: column;
		gap: 4px;
		position: sticky;
		top: 84px;
	}

	.nav-tab {
		display: flex;
		align-items: center;
		gap: 12px;
		padding: 11px 14px;
		border-radius: 8px;
		background: transparent;
		border: none;
		color: var(--text-secondary);
		font-size: 13px;
		font-weight: 600;
		cursor: pointer;
		transition: all 150ms ease;
		text-align: left;
		width: 100%;
	}

	.nav-tab:hover {
		background: rgba(255, 255, 255, 0.04);
		color: var(--text-primary);
	}

	.nav-tab.active {
		background: rgba(212, 255, 0, 0.1);
		color: var(--brand-lime);
	}

	.nav-tab.danger:hover {
		background: rgba(239, 68, 68, 0.1);
		color: #ef4444;
	}

	.nav-tab.danger.active {
		background: rgba(239, 68, 68, 0.15);
		color: #ef4444;
	}

	.nav-divider {
		height: 1px;
		background: var(--border-subtle);
		margin: 6px 0;
	}

	/* Panel Cards */
	.settings-panel {
		min-width: 0;
	}

	.panel-card {
		background: var(--bg-surface);
		border: 1px solid var(--border-subtle);
		border-radius: 12px;
		padding: 28px;
		display: flex;
		flex-direction: column;
		gap: 24px;
	}

	.danger-zone-card {
		border-color: rgba(239, 68, 68, 0.3);
	}

	.card-header {
		border-bottom: 1px solid var(--border-subtle);
		padding-bottom: 16px;
	}

	.header-action-row {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 16px;
	}

	.danger-header-row {
		display: flex;
		align-items: center;
		gap: 12px;
	}

	.card-title {
		font-size: 18px;
		font-weight: 700;
		margin: 0 0 4px;
	}

	.card-desc {
		font-size: 13px;
		color: var(--text-secondary);
		margin: 0;
	}

	/* Alerts */
	.alert-success {
		display: flex;
		align-items: center;
		gap: 10px;
		padding: 12px 16px;
		background: rgba(16, 185, 129, 0.1);
		border: 1px solid rgba(16, 185, 129, 0.3);
		border-radius: 8px;
		color: #34d399;
		font-size: 13px;
	}

	.alert-error {
		display: flex;
		align-items: center;
		gap: 10px;
		padding: 12px 16px;
		background: rgba(239, 68, 68, 0.1);
		border: 1px solid rgba(239, 68, 68, 0.3);
		border-radius: 8px;
		color: #f87171;
		font-size: 13px;
	}

	/* Profile Hero */
	.profile-hero {
		display: flex;
		align-items: center;
		gap: 16px;
		padding: 16px;
		background: var(--bg-elevated);
		border: 1px solid var(--border-subtle);
		border-radius: 10px;
		margin-bottom: 6px;
	}

	.avatar-large {
		width: 56px;
		height: 56px;
		border-radius: 50%;
		background: linear-gradient(135deg, #1f242d, #12141a);
		border: 2px solid var(--brand-lime);
		color: var(--brand-lime);
		font-weight: 700;
		font-size: 18px;
		display: flex;
		align-items: center;
		justify-content: center;
	}

	.avatar-name {
		font-size: 16px;
		font-weight: 700;
		color: var(--text-primary);
	}

	.avatar-badge {
		font-size: 11px;
		color: var(--text-muted);
		text-transform: uppercase;
		letter-spacing: 0.05em;
	}

	/* Form Elements */
	.settings-form {
		display: flex;
		flex-direction: column;
		gap: 20px;
	}

	.form-group {
		display: flex;
		flex-direction: column;
		gap: 6px;
	}

	.form-label {
		font-size: 13px;
		font-weight: 600;
		color: var(--text-primary);
	}

	.field-hint {
		font-size: 12px;
		color: var(--text-muted);
		line-height: 1.4;
	}

	.form-input, .form-textarea {
		background: #0d0e12;
		border: 1px solid var(--border-subtle);
		border-radius: 8px;
		padding: 10px 14px;
		font-size: 14px;
		color: var(--text-primary);
		font-family: inherit;
		transition: border-color 150ms ease;
	}

	.form-input:focus, .form-textarea:focus {
		outline: none;
		border-color: var(--brand-lime);
	}

	.form-input.readonly {
		background: #111216;
		color: var(--text-secondary);
		cursor: default;
	}

	.input-prefix-wrapper {
		display: flex;
		align-items: center;
		background: #0d0e12;
		border: 1px solid var(--border-subtle);
		border-radius: 8px;
		overflow: hidden;
	}

	.input-prefix-wrapper:focus-within {
		border-color: var(--brand-lime);
	}

	.prefix {
		padding: 0 12px;
		color: var(--text-muted);
		font-size: 14px;
		font-weight: 600;
	}

	.form-input.with-prefix {
		border: none;
		background: transparent;
		padding-left: 0;
	}

	.email-display-row {
		display: flex;
		align-items: center;
		gap: 12px;
	}

	.verified-pill {
		display: inline-flex;
		align-items: center;
		gap: 4px;
		padding: 6px 10px;
		border-radius: 6px;
		background: rgba(16, 185, 129, 0.12);
		border: 1px solid rgba(16, 185, 129, 0.25);
		color: #34d399;
		font-size: 12px;
		font-weight: 600;
		flex-shrink: 0;
	}

	.password-wrapper {
		position: relative;
		display: flex;
		align-items: center;
	}

	.password-wrapper input {
		width: 100%;
		padding-right: 42px;
	}

	.pass-toggle {
		position: absolute;
		right: 12px;
		background: transparent;
		border: none;
		color: var(--text-muted);
		cursor: pointer;
		display: flex;
		align-items: center;
	}

	.pass-toggle:hover {
		color: var(--text-primary);
	}

	.strength-meter {
		display: flex;
		align-items: center;
		gap: 12px;
		margin-top: 4px;
	}

	.meter-bar {
		flex: 1;
		height: 4px;
		background: #1f242d;
		border-radius: 2px;
		overflow: hidden;
	}

	.meter-fill {
		height: 100%;
		transition: width 200ms ease, background 200ms ease;
	}

	.meter-text {
		font-size: 12px;
		font-weight: 600;
	}

	/* Buttons & Actions */
	.form-actions {
		display: flex;
		justify-content: flex-start;
		padding-top: 8px;
	}

	.primary-btn {
		display: inline-flex;
		align-items: center;
		gap: 8px;
		padding: 10px 18px;
		background: var(--brand-lime);
		border: none;
		border-radius: 8px;
		color: #0b0c0e;
		font-size: 13px;
		font-weight: 700;
		cursor: pointer;
		transition: opacity 150ms ease;
	}

	.primary-btn:hover:not(:disabled) {
		opacity: 0.9;
	}

	.primary-btn:disabled {
		opacity: 0.5;
		cursor: not-allowed;
	}

	.secondary-btn {
		display: inline-flex;
		align-items: center;
		gap: 6px;
		padding: 8px 14px;
		background: rgba(255, 255, 255, 0.05);
		border: 1px solid var(--border-subtle);
		border-radius: 6px;
		color: var(--text-primary);
		font-size: 12px;
		font-weight: 600;
		cursor: pointer;
		transition: background 150ms ease;
	}

	.secondary-btn:hover:not(:disabled) {
		background: rgba(255, 255, 255, 0.1);
	}

	.danger-btn {
		display: inline-flex;
		align-items: center;
		gap: 8px;
		padding: 10px 18px;
		background: #dc2626;
		border: none;
		border-radius: 8px;
		color: #ffffff;
		font-size: 13px;
		font-weight: 700;
		cursor: pointer;
		transition: opacity 150ms ease;
	}

	.danger-btn:hover:not(:disabled) {
		opacity: 0.9;
	}

	.danger-btn:disabled {
		opacity: 0.4;
		cursor: not-allowed;
	}

	.refresh-btn {
		display: inline-flex;
		align-items: center;
		gap: 6px;
		padding: 6px 12px;
		border-radius: 6px;
		background: #181a1f;
		border: 1px solid var(--border-subtle);
		color: var(--text-secondary);
		font-size: 12px;
		font-weight: 600;
		cursor: pointer;
	}

	.refresh-btn:hover {
		color: var(--text-primary);
		border-color: var(--border-accent);
	}

	/* Sub-Cards */
	.sub-card {
		background: #0e0f13;
		border: 1px solid var(--border-subtle);
		border-radius: 10px;
		padding: 20px;
		display: flex;
		flex-direction: column;
		gap: 12px;
		margin-top: 12px;
	}

	.sub-card-header {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 16px;
	}

	.sub-card-title-row {
		display: flex;
		align-items: center;
		gap: 8px;
	}

	.sub-title {
		font-size: 14px;
		font-weight: 700;
		margin: 0;
	}

	.sub-desc {
		font-size: 13px;
		color: var(--text-secondary);
		margin: 0;
		line-height: 1.5;
	}

	.security-affirmation {
		background: var(--bg-surface);
		border: 1px solid var(--border-subtle);
		border-radius: 8px;
		padding: 14px 16px;
		margin-top: 6px;
	}

	.affirmation-title {
		font-size: 12px;
		font-weight: 700;
		color: var(--text-primary);
		text-transform: uppercase;
		letter-spacing: 0.05em;
		margin-bottom: 8px;
	}

	.affirmation-grid {
		display: grid;
		grid-template-columns: repeat(2, 1fr);
		gap: 8px;
	}

	.aff-item {
		display: flex;
		align-items: center;
		gap: 6px;
		font-size: 12px;
		color: var(--text-secondary);
	}

	/* Preferences Controls */
	.pref-group {
		display: flex;
		flex-direction: column;
		gap: 6px;
	}

	.pref-label {
		font-size: 13px;
		font-weight: 600;
		color: var(--text-primary);
	}

	.pref-desc {
		font-size: 12px;
		color: var(--text-muted);
		margin-bottom: 8px;
	}

	.ratio-options-grid {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
		gap: 10px;
	}

	.ratio-card {
		background: #0d0e12;
		border: 1px solid var(--border-subtle);
		border-radius: 8px;
		padding: 12px 14px;
		display: flex;
		flex-direction: column;
		gap: 4px;
		text-align: left;
		cursor: pointer;
		transition: all 150ms ease;
	}

	.ratio-card:hover {
		border-color: var(--border-accent);
		background: #14161c;
	}

	.ratio-card.selected {
		border-color: var(--brand-lime);
		background: rgba(212, 255, 0, 0.05);
	}

	.ratio-header {
		display: flex;
		align-items: center;
		justify-content: space-between;
	}

	.ratio-name {
		font-size: 13px;
		font-weight: 700;
		color: var(--text-primary);
	}

	.ratio-dims {
		font-size: 11px;
		color: var(--text-muted);
	}

	.ratio-desc {
		font-size: 11px;
		color: var(--brand-lime);
	}

	.pill-group {
		display: flex;
		flex-wrap: wrap;
		gap: 8px;
	}

	.pill-btn {
		background: #0d0e12;
		border: 1px solid var(--border-subtle);
		border-radius: 6px;
		padding: 8px 14px;
		color: var(--text-secondary);
		font-size: 12px;
		font-weight: 600;
		cursor: pointer;
		transition: all 150ms ease;
	}

	.pill-btn:hover {
		color: var(--text-primary);
		border-color: var(--border-accent);
	}

	.pill-btn.selected {
		background: rgba(212, 255, 0, 0.1);
		border-color: var(--brand-lime);
		color: var(--brand-lime);
	}

	.pref-row-toggle {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 16px;
		padding: 14px 16px;
		background: var(--bg-elevated);
		border: 1px solid var(--border-subtle);
		border-radius: 8px;
	}

	.toggle-meta {
		display: flex;
		flex-direction: column;
		gap: 2px;
	}

	.toggle-title {
		font-size: 13px;
		font-weight: 600;
		color: var(--text-primary);
	}

	.toggle-desc {
		font-size: 12px;
		color: var(--text-muted);
	}

	.switch-btn {
		width: 44px;
		height: 24px;
		background: #252830;
		border-radius: 999px;
		border: none;
		position: relative;
		cursor: pointer;
		transition: background 200ms ease;
		padding: 2px;
		flex-shrink: 0;
	}

	.switch-btn.active {
		background: var(--brand-lime);
	}

	.switch-thumb {
		width: 20px;
		height: 20px;
		background: #ffffff;
		border-radius: 50%;
		transition: transform 200ms ease;
	}

	.switch-btn.active .switch-thumb {
		transform: translateX(20px);
		background: #0b0c0e;
	}

	/* Storage Gauge Card */
	.storage-gauge-card {
		background: #0d0e12;
		border: 1px solid var(--border-subtle);
		border-radius: 10px;
		padding: 24px;
		display: flex;
		flex-direction: column;
		gap: 16px;
	}

	.gauge-top {
		display: flex;
		align-items: flex-end;
		justify-content: space-between;
	}

	.gauge-stat {
		display: flex;
		align-items: baseline;
		gap: 8px;
	}

	.gauge-num {
		font-size: 28px;
		font-weight: 800;
		color: var(--text-primary);
		letter-spacing: -0.02em;
	}

	.gauge-total {
		font-size: 14px;
		color: var(--text-muted);
	}

	.gauge-percent-badge {
		font-size: 12px;
		font-weight: 700;
		color: var(--brand-lime);
		background: rgba(212, 255, 0, 0.1);
		padding: 4px 10px;
		border-radius: 6px;
	}

	.multi-bar {
		height: 12px;
		background: #1a1c22;
		border-radius: 6px;
		overflow: hidden;
		display: flex;
	}

	.bar-segment {
		height: 100%;
		transition: width 300ms ease;
	}

	.asset-seg {
		background: #38bdf8;
	}

	.render-seg {
		background: #a78bfa;
	}

	.gauge-legend {
		display: flex;
		flex-wrap: wrap;
		gap: 16px;
		padding-top: 4px;
	}

	.legend-item {
		display: flex;
		align-items: center;
		gap: 6px;
		font-size: 12px;
		color: var(--text-secondary);
	}

	.legend-dot {
		width: 8px;
		height: 8px;
		border-radius: 50%;
	}

	.asset-dot {
		background: #38bdf8;
	}

	.render-dot {
		background: #a78bfa;
	}

	.free-dot {
		background: #1a1c22;
		border: 1px solid var(--border-subtle);
	}

	/* Stats Metric Grid */
	.stats-metric-grid {
		display: grid;
		grid-template-columns: repeat(3, 1fr);
		gap: 16px;
	}

	.stat-box {
		background: var(--bg-elevated);
		border: 1px solid var(--border-subtle);
		border-radius: 8px;
		padding: 16px;
		display: flex;
		align-items: center;
		gap: 14px;
	}

	.stat-icon-wrap {
		width: 40px;
		height: 40px;
		border-radius: 8px;
		background: #0d0e12;
		display: flex;
		align-items: center;
		justify-content: center;
		flex-shrink: 0;
	}

	.stat-body {
		display: flex;
		flex-direction: column;
		gap: 2px;
		min-width: 0;
	}

	.stat-label {
		font-size: 11px;
		color: var(--text-muted);
		text-transform: uppercase;
		letter-spacing: 0.05em;
	}

	.stat-val {
		font-size: 14px;
		font-weight: 700;
		color: var(--text-primary);
	}

	.stat-sub {
		font-size: 11px;
		color: var(--text-secondary);
	}

	/* Danger Zone */
	.danger-warning-box {
		background: rgba(239, 68, 68, 0.08);
		border: 1px solid rgba(239, 68, 68, 0.2);
		border-radius: 8px;
		padding: 16px;
		display: flex;
		flex-direction: column;
		gap: 8px;
	}

	.dw-title {
		font-size: 13px;
		font-weight: 700;
		color: #f87171;
		margin: 0;
	}

	.dw-list {
		margin: 0;
		padding-left: 20px;
		font-size: 12px;
		color: #fca5a5;
		line-height: 1.6;
	}

	/* Utility */
	:global(.text-lime) {
		color: var(--brand-lime) !important;
	}
	:global(.text-sky) {
		color: #38bdf8 !important;
	}
	:global(.text-violet) {
		color: #a78bfa !important;
	}
	:global(.text-rose) {
		color: #f87171 !important;
	}

	.spinner {
		width: 14px;
		height: 14px;
		border: 2px solid rgba(0, 0, 0, 0.2);
		border-top-color: currentColor;
		border-radius: 50%;
		animation: spin 0.6s linear infinite;
	}

	:global(.spinning) {
		animation: spin 1s linear infinite;
	}

	@keyframes spin {
		to {
			transform: rotate(360deg);
		}
	}

	@media (max-width: 840px) {
		.settings-grid {
			grid-template-columns: 1fr;
		}
		.settings-nav {
			position: static;
			flex-direction: row;
			overflow-x: auto;
		}
		.stats-metric-grid {
			grid-template-columns: 1fr;
		}
		.affirmation-grid {
			grid-template-columns: 1fr;
		}
	}
</style>
