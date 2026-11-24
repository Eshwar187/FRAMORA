<script lang="ts">
	import { onMount } from 'svelte';
	import { auth } from '$lib/stores/authStore.svelte';
	import { adminStore } from '$lib/stores/adminStore.svelte';

	// Modals and dialog states
	let suspendModalOpen = $state(false);
	let targetUser = $state<any>(null);
	let suspendReason = $state('');

	let roleModalOpen = $state(false);
	let newRole = $state('user');
	let roleReason = $state('');

	let cleanupModalOpen = $state(false);
	let confirmCleanupChecked = $state(false);

	let maintenanceModalOpen = $state(false);
	let maintenanceReason = $state('');

	let flagModalOpen = $state(false);
	let activeFlagKey = $state('');
	let flagName = $state('');
	let flagDesc = $state('');
	let flagEnabled = $state(false);
	let flagRollout = $state(0);

	// Navigation items
	const navSections = [
		{ id: 'overview', label: 'Platform Overview', icon: '📊' },
		{ id: 'users', label: 'User Operations', icon: '👥' },
		{ id: 'projects', label: 'Projects & Workspaces', icon: '📁' },
		{ id: 'media', label: 'Media & Storage', icon: '💾' },
		{ id: 'renders', label: 'Render Operations', icon: '⚡' },
		{ id: 'ai', label: 'AI Service Governance', icon: '🧠' },
		{ id: 'flags', label: 'Feature Flags', icon: '🚩' },
		{ id: 'maintenance', label: 'Emergency Controls', icon: '🚨' },
		{ id: 'health', label: 'System Health', icon: '🩺' },
		{ id: 'audit', label: 'Administrative Audit', icon: '📜' }
	];

	const isOwner = $derived(auth.user?.role === 'owner' || auth.user?.is_superuser === true);
	const isAdmin = $derived(isOwner || auth.user?.role === 'admin');

	onMount(async () => {
		if (auth.isAuthenticated) {
			adminStore.loadSectionData('overview');
		}
	});

	function openSuspend(user: any) {
		targetUser = user;
		suspendReason = '';
		suspendModalOpen = true;
	}

	function openRole(user: any) {
		targetUser = user;
		newRole = user.role || 'user';
		roleReason = '';
		roleModalOpen = true;
	}

	function openEditFlag(flag?: any) {
		if (flag) {
			activeFlagKey = flag.key;
			flagName = flag.name;
			flagDesc = flag.description || '';
			flagEnabled = flag.is_enabled;
			flagRollout = flag.rollout_percentage;
		} else {
			activeFlagKey = '';
			flagName = '';
			flagDesc = '';
			flagEnabled = false;
			flagRollout = 0;
		}
		flagModalOpen = true;
	}

	async function submitSuspend() {
		if (!targetUser || !suspendReason) return;
		await adminStore.suspendUser(targetUser.id, suspendReason);
		suspendModalOpen = false;
	}

	async function submitRole() {
		if (!targetUser) return;
		await adminStore.changeUserRole(targetUser.id, newRole, roleReason);
		roleModalOpen = false;
	}

	async function submitCleanup() {
		if (!confirmCleanupChecked) return;
		await adminStore.cleanupOrphanedMedia(true);
		cleanupModalOpen = false;
		confirmCleanupChecked = false;
	}

	async function submitMaintenanceToggle(currentActive: boolean) {
		await adminStore.setMaintenance(!currentActive, maintenanceReason);
		maintenanceModalOpen = false;
		maintenanceReason = '';
	}

	async function saveFlag() {
		if (!activeFlagKey || !flagName) return;
		await adminStore.updateFeatureFlag(activeFlagKey, {
			name: flagName,
			description: flagDesc,
			is_enabled: flagEnabled,
			rollout_percentage: flagRollout
		});
		flagModalOpen = false;
	}
</script>

<svelte:head>
	<title>Owner Control Center — FRAMORA Admin</title>
</svelte:head>

<div class="admin-layout">
	<!-- Left Navigation Sidebar -->
	<aside class="admin-sidebar">
		<div class="sidebar-header">
			<div class="brand-row">
				<span class="brand-dot"></span>
				<span class="brand-title">FRAMORA</span>
			</div>
			<div class="role-badge" class:is-owner={isOwner}>
				{isOwner ? 'PLATFORM OWNER' : 'ADMINISTRATOR'}
			</div>
		</div>

		<nav class="sidebar-nav">
			{#each navSections as section}
				<button
					class="nav-item"
					class:active={adminStore.activeSection === section.id}
					onclick={() => adminStore.setSection(section.id)}
				>
					<span class="nav-icon">{section.icon}</span>
					<span class="nav-label">{section.label}</span>
				</button>
			{/each}
		</nav>

		<div class="sidebar-footer">
			<a href="/workspace" class="exit-link">
				<span>←</span> Back to Studio
			</a>
		</div>
	</aside>

	<!-- Main Content Work Area -->
	<main class="admin-main">
		<!-- Top Bar Status -->
		<header class="admin-topbar">
			<div class="topbar-left">
				<h1 class="page-title">
					{navSections.find((s) => s.id === adminStore.activeSection)?.label || 'Control Center'}
				</h1>
				<span class="live-indicator">LIVE TELEMETRY</span>
			</div>

			<div class="topbar-right">
				{#if adminStore.health}
					<div class="health-pill" class:healthy={adminStore.health.overall_status === 'healthy'} class:degraded={adminStore.health.overall_status !== 'healthy'}>
						<span class="status-dot"></span>
						<span>SYSTEM {adminStore.health.overall_status.toUpperCase()}</span>
					</div>
				{/if}
				<div class="user-chip">
					<span class="user-email">{auth.user?.email}</span>
				</div>
			</div>
		</header>

		<!-- Notification Toasts -->
		{#if adminStore.error}
			<div class="alert-box error-alert">
				<span class="alert-icon">⚠️</span>
				<div class="alert-content">{adminStore.error}</div>
				<button class="alert-close" onclick={() => adminStore.clearMessages()}>×</button>
			</div>
		{/if}

		{#if adminStore.successMessage}
			<div class="alert-box success-alert">
				<span class="alert-icon">✓</span>
				<div class="alert-content">{adminStore.successMessage}</div>
				<button class="alert-close" onclick={() => adminStore.clearMessages()}>×</button>
			</div>
		{/if}

		<!-- Active View Content -->
		<div class="admin-body">
			{#if adminStore.isLoading && !adminStore.overview && !adminStore.users.length}
				<div class="loading-state">
					<div class="spinner"></div>
					<p>Loading platform intelligence...</p>
				</div>
			{:else if adminStore.activeSection === 'overview'}
				<!-- 1. OVERVIEW SECTION -->
				<section class="section-overview">
					{#if adminStore.overview}
						<div class="metrics-grid">
							<div class="metric-card">
								<div class="metric-label">ACTIVE CREATORS</div>
								<div class="metric-val text-acid">{adminStore.overview.user_metrics.active_users}</div>
								<div class="metric-sub">
									Total: {adminStore.overview.user_metrics.total_users} | Suspended: {adminStore.overview.user_metrics.suspended_users}
								</div>
							</div>

							<div class="metric-card">
								<div class="metric-label">PROJECT WORKSPACES</div>
								<div class="metric-val">{adminStore.overview.project_metrics.total_projects}</div>
								<div class="metric-sub">+{adminStore.overview.project_metrics.new_projects_in_period} created this month</div>
							</div>

							<div class="metric-card">
								<div class="metric-label">MANAGED STORAGE</div>
								<div class="metric-val">{adminStore.overview.media_metrics.total_storage_gb} GB</div>
								<div class="metric-sub">
									{adminStore.overview.media_metrics.total_media_assets} assets ({adminStore.overview.media_metrics.video_assets} video, {adminStore.overview.media_metrics.audio_assets} audio)
								</div>
							</div>

							<div class="metric-card">
								<div class="metric-label">RENDER THROUGHPUT</div>
								<div class="metric-val text-cyan">{adminStore.overview.render_metrics.renders_completed}</div>
								<div class="metric-sub">
									Queued: {adminStore.overview.render_metrics.renders_queued} | Failed: {adminStore.overview.render_metrics.renders_failed}
								</div>
							</div>
						</div>

						<!-- Recent Administrative Audit Stream -->
						<div class="card panel-card mt-6">
							<div class="panel-header">
								<h3>Recent Control Center Audit Log</h3>
								<button class="btn-text" onclick={() => adminStore.setSection('audit')}>View Full Log →</button>
							</div>
							<div class="table-container">
								<table class="data-table">
									<thead>
										<tr>
											<th>Timestamp</th>
											<th>Actor</th>
											<th>Action</th>
											<th>Target</th>
											<th>Status</th>
										</tr>
									</thead>
									<tbody>
										{#each adminStore.overview.recent_audit_logs as log}
											<tr>
												<td class="text-mono">{new Date(log.created_at).toLocaleString()}</td>
												<td>{log.actor_email}</td>
												<td><span class="badge-action">{log.action}</span></td>
												<td>{log.target_resource} {log.target_id ? `(${log.target_id.slice(0, 8)})` : ''}</td>
												<td><span class="badge-status status-{log.status}">{log.status}</span></td>
											</tr>
										{/each}
									</tbody>
								</table>
							</div>
						</div>
					{/if}
				</section>

			{:else if adminStore.activeSection === 'users'}
				<!-- 2. USER OPERATIONS SECTION -->
				<section class="section-users">
					<div class="filter-bar">
						<input
							type="text"
							placeholder="Search by email or studio name..."
							class="search-input"
							bind:value={adminStore.userSearch}
							onkeydown={(e) => e.key === 'Enter' && adminStore.fetchUsers(1)}
						/>
						<select class="filter-select" bind:value={adminStore.userRoleFilter} onchange={() => adminStore.fetchUsers(1)}>
							<option value="">All Roles</option>
							<option value="owner">Platform Owners</option>
							<option value="admin">Administrators</option>
							<option value="user">Creators</option>
						</select>
						<button class="btn-primary" onclick={() => adminStore.fetchUsers(1)}>Search</button>
					</div>

					<div class="card mt-4">
						<div class="table-container">
							<table class="data-table">
								<thead>
									<tr>
										<th>User</th>
										<th>Role</th>
										<th>Projects</th>
										<th>Media</th>
										<th>Renders</th>
										<th>Account State</th>
										<th>Actions</th>
									</tr>
								</thead>
								<tbody>
									{#each adminStore.users as user}
										<tr class:row-suspended={user.is_suspended}>
											<td>
												<div class="user-cell">
													<span class="cell-title">{user.email}</span>
													<span class="cell-sub">{user.studio_name || 'Personal Studio'} • ID: {user.id.slice(0, 8)}</span>
												</div>
											</td>
											<td>
												<span class="badge-role role-{user.role}">{user.role.toUpperCase()}</span>
											</td>
											<td class="text-center">{user.project_count}</td>
											<td class="text-center">{user.media_count}</td>
											<td class="text-center">{user.render_count}</td>
											<td>
												{#if user.is_suspended}
													<span class="badge-suspended">SUSPENDED</span>
												{:else}
													<span class="badge-active">ACTIVE</span>
												{/if}
											</td>
											<td>
												<div class="action-buttons">
													{#if user.is_suspended}
														<button class="btn-small btn-success" onclick={() => adminStore.reactivateUser(user.id)}>Reactivate</button>
													{:else}
														<button class="btn-small btn-danger" onclick={() => openSuspend(user)}>Suspend</button>
													{/if}

													{#if isOwner}
														<button class="btn-small btn-secondary" onclick={() => openRole(user)}>Role</button>
													{/if}

													<button class="btn-small btn-ghost" onclick={() => adminStore.revokeUserSessions(user.id)} title="Revoke all active sessions">Revoke Sessions</button>
												</div>
											</td>
										</tr>
									{/each}
								</tbody>
							</table>
						</div>
					</div>
				</section>

			{:else if adminStore.activeSection === 'projects'}
				<!-- 3. PROJECTS SECTION -->
				<section class="section-projects">
					<div class="filter-bar">
						<input
							type="text"
							placeholder="Search project titles..."
							class="search-input"
							bind:value={adminStore.projectSearch}
							onkeydown={(e) => e.key === 'Enter' && adminStore.fetchProjects(1)}
						/>
						<button class="btn-primary" onclick={() => adminStore.fetchProjects(1)}>Filter</button>
					</div>

					<div class="card mt-4">
						<table class="data-table">
							<thead>
								<tr>
									<th>Project Title</th>
									<th>Owner / Creator</th>
									<th>Timeline Assets</th>
									<th>Renders</th>
									<th>Last Modified</th>
								</tr>
							</thead>
							<tbody>
								{#each adminStore.projects as proj}
									<tr>
										<td>
											<div class="cell-title">{proj.title}</div>
											<div class="cell-sub">ID: {proj.id}</div>
										</td>
										<td>
											<div>{proj.user_email || 'Unknown'}</div>
											<div class="cell-sub">{proj.user_studio || 'Personal Studio'}</div>
										</td>
										<td>{proj.asset_count} assets</td>
										<td>{proj.render_count} renders</td>
										<td class="text-mono">{proj.updated_at ? new Date(proj.updated_at).toLocaleString() : 'N/A'}</td>
									</tr>
								{/each}
							</tbody>
						</table>
					</div>
				</section>

			{:else if adminStore.activeSection === 'media'}
				<!-- 4. MEDIA & STORAGE SECTION -->
				<section class="section-media">
					<div class="filter-bar">
						<input
							type="text"
							placeholder="Search media filename..."
							class="search-input"
							bind:value={adminStore.mediaSearch}
							onkeydown={(e) => e.key === 'Enter' && adminStore.fetchMedia(1)}
						/>
						<select class="filter-select" bind:value={adminStore.mediaTypeFilter} onchange={() => adminStore.fetchMedia(1)}>
							<option value="">All Types</option>
							<option value="video">Video</option>
							<option value="audio">Audio</option>
							<option value="image">Image</option>
						</select>
						<button class="btn-primary" onclick={() => adminStore.fetchMedia(1)}>Filter</button>

						{#if isOwner}
							<button class="btn-danger ml-auto" onclick={() => (cleanupModalOpen = true)}>
								🧹 Cleanup Unreferenced Media
							</button>
						{/if}
					</div>

					<div class="card mt-4">
						<table class="data-table">
							<thead>
								<tr>
									<th>Filename</th>
									<th>Type</th>
									<th>Size</th>
									<th>Owner</th>
									<th>Project References</th>
									<th>Proxy Status</th>
								</tr>
							</thead>
							<tbody>
								{#each adminStore.media as m}
									<tr>
										<td>
											<div class="cell-title">{m.original_filename}</div>
											<div class="cell-sub">ID: {m.id.slice(0, 12)}</div>
										</td>
										<td><span class="badge-type">{m.media_type.toUpperCase()}</span></td>
										<td class="text-mono">{(m.file_size_bytes / (1024 * 1024)).toFixed(2)} MB</td>
										<td>{m.user_email}</td>
										<td>
											<span class="badge-ref" class:is-orphaned={m.project_count === 0}>
												{m.project_count} projects
											</span>
										</td>
										<td>
											<span class="badge-proxy" class:has-proxy={m.has_proxy}>
												{m.has_proxy ? 'Ready' : 'Original Only'}
											</span>
										</td>
									</tr>
								{/each}
							</tbody>
						</table>
					</div>
				</section>

			{:else if adminStore.activeSection === 'renders'}
				<!-- 5. RENDERS SECTION -->
				<section class="section-renders">
					<div class="filter-bar">
						<select class="filter-select" bind:value={adminStore.renderStatusFilter} onchange={() => adminStore.fetchRenders(1)}>
							<option value="">All Render States</option>
							<option value="queued">Queued</option>
							<option value="rendering">In Progress</option>
							<option value="completed">Completed</option>
							<option value="failed">Failed</option>
							<option value="cancelled">Cancelled</option>
						</select>
						<button class="btn-primary" onclick={() => adminStore.fetchRenders(1)}>Refresh</button>
					</div>

					<div class="card mt-4">
						<table class="data-table">
							<thead>
								<tr>
									<th>Job ID / Project</th>
									<th>Creator</th>
									<th>Status</th>
									<th>Progress</th>
									<th>Resolution</th>
									<th>Actions</th>
								</tr>
							</thead>
							<tbody>
								{#each adminStore.renders as r}
									<tr>
										<td>
											<div class="cell-title">{r.project_title || 'Untitled Project'}</div>
											<div class="cell-sub text-mono">ID: {r.id.slice(0, 10)}</div>
										</td>
										<td>{r.user_email || 'N/A'}</td>
										<td><span class="badge-status status-{r.status}">{r.status.toUpperCase()}</span></td>
										<td>
											<div class="progress-bar-wrap">
												<div class="progress-fill" style="width: {r.progress}%"></div>
												<span class="progress-num">{r.progress}%</span>
											</div>
										</td>
										<td>{r.resolution || '1080p'} ({r.target_format || 'MP4'})</td>
										<td>
											<div class="action-buttons">
												{#if r.status === 'failed' || r.status === 'cancelled'}
													<button class="btn-small btn-secondary" onclick={() => adminStore.retryRender(r.id)}>Retry</button>
												{:else if r.status === 'queued' || r.status === 'rendering'}
													<button class="btn-small btn-danger" onclick={() => adminStore.cancelRender(r.id)}>Cancel</button>
												{/if}
											</div>
										</td>
									</tr>
								{/each}
							</tbody>
						</table>
					</div>
				</section>

			{:else if adminStore.activeSection === 'ai'}
				<!-- 6. AI SERVICE GOVERNANCE -->
				<section class="section-ai">
					<div class="card">
						<div class="panel-header">
							<h3>AI Capability Operational Governance</h3>
							<p class="panel-subtitle">Manage feature enablement, rate limits and model throughput ceilings.</p>
						</div>
						<div class="ai-capability-grid">
							{#each adminStore.aiServices as ai}
								<div class="ai-card" class:disabled={!ai.is_enabled}>
									<div class="ai-card-header">
										<div>
											<div class="ai-name">{ai.name}</div>
											<div class="ai-id text-mono">{ai.capability_id}</div>
										</div>
										<label class="switch">
											<input
												type="checkbox"
												checked={ai.is_enabled}
												onchange={(e) => adminStore.toggleAIService(ai.capability_id, (e.target as HTMLInputElement).checked)}
											/>
											<span class="slider"></span>
										</label>
									</div>

									<div class="ai-specs">
										<div class="spec-row">
											<span>Processing Ceiling:</span>
											<span class="text-mono">{ai.max_processing_duration_sec}s</span>
										</div>
										<div class="spec-row">
											<span>Rate Limit:</span>
											<span class="text-mono">{ai.rate_limit_per_min} req/min</span>
										</div>
										<div class="spec-row">
											<span>Status:</span>
											<span class="status-indicator" class:on={ai.is_enabled}>
												{ai.is_enabled ? 'OPERATIONAL' : 'PAUSED'}
											</span>
										</div>
									</div>
								</div>
							{/each}
						</div>
					</div>
				</section>

			{:else if adminStore.activeSection === 'flags'}
				<!-- 7. FEATURE FLAGS -->
				<section class="section-flags">
					<div class="filter-bar">
						<button class="btn-primary" onclick={() => openEditFlag()}>+ New Feature Flag</button>
					</div>

					<div class="card mt-4">
						<table class="data-table">
							<thead>
								<tr>
									<th>Flag Key & Name</th>
									<th>State</th>
									<th>Rollout %</th>
									<th>Targeted Users</th>
									<th>Actions</th>
								</tr>
							</thead>
							<tbody>
								{#each adminStore.featureFlags as flag}
									<tr>
										<td>
											<div class="cell-title">{flag.name}</div>
											<div class="cell-sub text-mono">{flag.key}</div>
										</td>
										<td>
											<span class="badge-flag" class:enabled={flag.is_enabled}>
												{flag.is_enabled ? 'ACTIVE' : 'INACTIVE'}
											</span>
										</td>
										<td class="text-mono">{flag.rollout_percentage}%</td>
										<td>{flag.user_targets?.length ? flag.user_targets.join(', ') : 'All qualified'}</td>
										<td>
											<button class="btn-small btn-secondary" onclick={() => openEditFlag(flag)}>Configure</button>
										</td>
									</tr>
								{/each}
							</tbody>
						</table>
					</div>
				</section>

			{:else if adminStore.activeSection === 'maintenance'}
				<!-- 8. MAINTENANCE & EMERGENCY SWITCHES -->
				<section class="section-maintenance">
					<div class="card maintenance-card" class:is-active={adminStore.maintenance?.is_maintenance_mode}>
						<div class="maintenance-header">
							<div class="icon-big">🚨</div>
							<div>
								<h2>Platform Maintenance Mode</h2>
								<p>
									When active, all non-admin API routes return HTTP 503 Service Unavailable with the configured message.
									Active owners and administrators retain full administrative access.
								</p>
							</div>
						</div>

						<div class="maintenance-status-box">
							<div class="status-row">
								<span>Current Platform State:</span>
								<strong class="state-text">
									{adminStore.maintenance?.is_maintenance_mode ? 'MAINTENANCE MODE ENGAGED' : 'PLATFORM LIVE & ACCEPTING TRAFFIC'}
								</strong>
							</div>
							{#if adminStore.maintenance?.reason}
								<div class="status-row">
									<span>Display Notice:</span>
									<span class="notice-text">{adminStore.maintenance.reason}</span>
								</div>
							{/if}
						</div>

						{#if isOwner}
							<div class="maintenance-actions">
								{#if adminStore.maintenance?.is_maintenance_mode}
									<button class="btn-success btn-lg" onclick={() => submitMaintenanceToggle(true)}>
										Deactivate Maintenance Mode
									</button>
								{:else}
									<button class="btn-danger btn-lg" onclick={() => (maintenanceModalOpen = true)}>
										Engage Platform Maintenance
									</button>
								{/if}
							</div>
						{:else}
							<p class="text-muted mt-4">Only Platform Owners may engage or deactivate emergency maintenance.</p>
						{/if}
					</div>
				</section>

			{:else if adminStore.activeSection === 'health'}
				<!-- 9. SYSTEM HEALTH TELEMETRY -->
				<section class="section-health">
					<div class="card">
						<div class="panel-header">
							<h3>Infrastructure Health Telemetry</h3>
							<button class="btn-secondary" onclick={() => adminStore.loadSectionData('health')}>Run Live Probe</button>
						</div>

						{#if adminStore.health}
							<div class="health-grid">
								<div class="health-card">
									<div class="health-header">
										<span class="health-title">PostgreSQL Database</span>
										<span class="badge-status status-{adminStore.health.database.status}">
											{adminStore.health.database.status.toUpperCase()}
										</span>
									</div>
									<div class="health-latency">
										Latency: <span class="text-mono">{adminStore.health.database.latency_ms ?? 'N/A'} ms</span>
									</div>
									<div class="health-msg">{adminStore.health.database.message}</div>
								</div>

								<div class="health-card">
									<div class="health-header">
										<span class="health-title">Redis Message Broker</span>
										<span class="badge-status status-{adminStore.health.redis.status}">
											{adminStore.health.redis.status.toUpperCase()}
										</span>
									</div>
									<div class="health-latency">
										Latency: <span class="text-mono">{adminStore.health.redis.latency_ms ?? 'N/A'} ms</span>
									</div>
									<div class="health-msg">{adminStore.health.redis.message}</div>
								</div>

								<div class="health-card">
									<div class="health-header">
										<span class="health-title">Storage Volume Writeability</span>
										<span class="badge-status status-{adminStore.health.storage.status}">
											{adminStore.health.storage.status.toUpperCase()}
										</span>
									</div>
									<div class="health-latency">
										Latency: <span class="text-mono">{adminStore.health.storage.latency_ms ?? 'N/A'} ms</span>
									</div>
									<div class="health-msg">{adminStore.health.storage.message}</div>
								</div>

								<div class="health-card">
									<div class="health-header">
										<span class="health-title">Celery Background Workers</span>
										<span class="badge-status status-{adminStore.health.celery_queues.status}">
											{adminStore.health.celery_queues.status.toUpperCase()}
										</span>
									</div>
									<div class="health-latency">
										Total Queued: <span class="text-mono">{adminStore.health.celery_queues.details?.total_queued ?? 'N/A'}</span>
									</div>
									<div class="health-msg">{adminStore.health.celery_queues.message}</div>
								</div>
							</div>
						{/if}
					</div>
				</section>

			{:else if adminStore.activeSection === 'audit'}
				<!-- 10. AUDIT LOGS -->
				<section class="section-audit">
					<div class="card">
						<div class="panel-header">
							<h3>Immutable Platform Audit Stream</h3>
							<button class="btn-secondary" onclick={() => adminStore.fetchAuditLogs()}>Refresh Log</button>
						</div>

						<table class="data-table mt-4">
							<thead>
								<tr>
									<th>Date & Time</th>
									<th>Actor</th>
									<th>Action</th>
									<th>Resource</th>
									<th>Target ID</th>
									<th>Status</th>
									<th>Reason</th>
								</tr>
							</thead>
							<tbody>
								{#each adminStore.auditLogs as log}
									<tr>
										<td class="text-mono">{new Date(log.created_at).toLocaleString()}</td>
										<td>{log.actor_email}</td>
										<td><span class="badge-action">{log.action}</span></td>
										<td>{log.target_resource}</td>
										<td class="text-mono">{log.target_id ? log.target_id.slice(0, 10) : '—'}</td>
										<td><span class="badge-status status-{log.status}">{log.status}</span></td>
										<td class="text-muted">{log.reason || 'Standard operation'}</td>
									</tr>
								{/each}
							</tbody>
						</table>
					</div>
				</section>
			{/if}
		</div>
	</main>
</div>

<!-- ========================================================================= -->
<!-- CONFIRMATION MODALS -->
<!-- ========================================================================= -->

<!-- Suspend User Modal -->
{#if suspendModalOpen}
	<div class="modal-backdrop">
		<div class="modal-box">
			<h3>Confirm Account Suspension</h3>
			<p>
				Are you sure you want to suspend account <strong>{targetUser?.email}</strong>?
				All active sessions will be terminated immediately and login will be blocked.
			</p>
			<div class="form-group mt-4">
				<label for="susp-reason">Suspension Justification (Required):</label>
				<textarea id="susp-reason" bind:value={suspendReason} placeholder="e.g. Terms of Service violation, suspicious activity"></textarea>
			</div>
			<div class="modal-actions">
				<button class="btn-ghost" onclick={() => (suspendModalOpen = false)}>Cancel</button>
				<button class="btn-danger" disabled={!suspendReason.trim()} onclick={submitSuspend}>Confirm Suspension</button>
			</div>
		</div>
	</div>
{/if}

<!-- Role Change Modal -->
{#if roleModalOpen}
	<div class="modal-backdrop">
		<div class="modal-box">
			<h3>Change Account Role</h3>
			<p>Modify administrative authorization level for <strong>{targetUser?.email}</strong>.</p>
			<div class="form-group mt-4">
				<label for="role-select">Select New Role:</label>
				<select id="role-select" bind:value={newRole}>
					<option value="user">Creator (Standard User)</option>
					<option value="admin">Platform Administrator</option>
					<option value="owner">Platform Owner (Full Authorization)</option>
				</select>
			</div>
			<div class="form-group mt-4">
				<label for="role-reason">Reason for Elevation / Demotion:</label>
				<input type="text" id="role-reason" bind:value={roleReason} placeholder="e.g. Team promotion" />
			</div>
			<div class="modal-actions">
				<button class="btn-ghost" onclick={() => (roleModalOpen = false)}>Cancel</button>
				<button class="btn-primary" onclick={submitRole}>Update Role</button>
			</div>
		</div>
	</div>
{/if}

<!-- Orphaned Media Cleanup Modal -->
{#if cleanupModalOpen}
	<div class="modal-backdrop">
		<div class="modal-box">
			<h3>Purge Unreferenced Media</h3>
			<p>
				This procedure scans the storage volume for media assets with exactly <strong>0 project timeline references</strong>
				and deletes their disk files and database records to reclaim storage space.
			</p>
			<div class="form-check mt-4">
				<label>
					<input type="checkbox" bind:checked={confirmCleanupChecked} />
					I understand this action permanently removes unreferenced files.
				</label>
			</div>
			<div class="modal-actions">
				<button class="btn-ghost" onclick={() => (cleanupModalOpen = false)}>Cancel</button>
				<button class="btn-danger" disabled={!confirmCleanupChecked} onclick={submitCleanup}>Purge Files Now</button>
			</div>
		</div>
	</div>
{/if}

<!-- Maintenance Toggle Modal -->
{#if maintenanceModalOpen}
	<div class="modal-backdrop">
		<div class="modal-box">
			<h3>Engage Emergency Maintenance</h3>
			<p>
				Activating maintenance mode will immediately lock out ordinary creator workflows.
				Enter an explanation notice displayed to active users.
			</p>
			<div class="form-group mt-4">
				<label for="maint-msg">Maintenance Notice:</label>
				<input type="text" id="maint-msg" bind:value={maintenanceReason} placeholder="e.g. Scheduled database maintenance in progress." />
			</div>
			<div class="modal-actions">
				<button class="btn-ghost" onclick={() => (maintenanceModalOpen = false)}>Cancel</button>
				<button class="btn-danger" onclick={() => submitMaintenanceToggle(false)}>Engage Maintenance Mode</button>
			</div>
		</div>
	</div>
{/if}

<!-- Feature Flag Modal -->
{#if flagModalOpen}
	<div class="modal-backdrop">
		<div class="modal-box">
			<h3>{activeFlagKey ? 'Edit Feature Flag' : 'Create Feature Flag'}</h3>
			<div class="form-group mt-2">
				<label for="flag-key">Flag Key (slug):</label>
				<input type="text" id="flag-key" bind:value={activeFlagKey} placeholder="e.g. new_shorts_engine" />
			</div>
			<div class="form-group mt-2">
				<label for="flag-name">Name:</label>
				<input type="text" id="flag-name" bind:value={flagName} placeholder="e.g. NextGen Shorts Generator" />
			</div>
			<div class="form-group mt-2">
				<label for="flag-desc">Description:</label>
				<input type="text" id="flag-desc" bind:value={flagDesc} placeholder="Enables Phase 2J.3 shorts model" />
			</div>
			<div class="form-group mt-2">
				<label for="flag-rollout">Rollout Percentage (0 - 100%): {flagRollout}%</label>
				<input type="range" id="flag-rollout" min="0" max="100" bind:value={flagRollout} />
			</div>
			<div class="form-check mt-2">
				<label>
					<input type="checkbox" bind:checked={flagEnabled} />
					Globally Enabled
				</label>
			</div>
			<div class="modal-actions">
				<button class="btn-ghost" onclick={() => (flagModalOpen = false)}>Cancel</button>
				<button class="btn-primary" onclick={saveFlag}>Save Flag</button>
			</div>
		</div>
	</div>
{/if}

<style>
	:global(body) {
		background-color: #0d0f12;
		color: #e2e8f0;
		font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
	}

	.admin-layout {
		display: flex;
		height: 100vh;
		overflow: hidden;
		background: #0d0f12;
	}

	.admin-sidebar {
		width: 260px;
		background: #13171d;
		border-right: 1px solid #242b35;
		display: flex;
		flex-direction: column;
	}

	.sidebar-header {
		padding: 20px 18px;
		border-bottom: 1px solid #242b35;
	}

	.brand-row {
		display: flex;
		align-items: center;
		gap: 8px;
	}

	.brand-dot {
		width: 10px;
		height: 10px;
		border-radius: 50%;
		background: #c3f53b;
		box-shadow: 0 0 10px rgba(195, 245, 59, 0.5);
	}

	.brand-title {
		font-weight: 800;
		font-size: 1.1rem;
		letter-spacing: 0.1em;
		color: #fff;
	}

	.role-badge {
		margin-top: 8px;
		font-size: 0.68rem;
		font-weight: 700;
		padding: 2px 8px;
		border-radius: 4px;
		display: inline-block;
		background: #1e2633;
		color: #94a3b8;
		border: 1px solid #2c384a;
	}

	.role-badge.is-owner {
		background: rgba(195, 245, 59, 0.15);
		color: #c3f53b;
		border-color: rgba(195, 245, 59, 0.3);
	}

	.sidebar-nav {
		flex: 1;
		padding: 12px 8px;
		overflow-y: auto;
		display: flex;
		flex-direction: column;
		gap: 4px;
	}

	.nav-item {
		display: flex;
		align-items: center;
		gap: 12px;
		padding: 10px 12px;
		background: transparent;
		border: none;
		color: #94a3b8;
		font-size: 0.88rem;
		font-weight: 500;
		border-radius: 6px;
		cursor: pointer;
		text-align: left;
		transition: all 0.15s ease;
	}

	.nav-item:hover {
		background: #1a212b;
		color: #fff;
	}

	.nav-item.active {
		background: #202936;
		color: #c3f53b;
		font-weight: 600;
		border-left: 3px solid #c3f53b;
	}

	.sidebar-footer {
		padding: 16px;
		border-top: 1px solid #242b35;
	}

	.exit-link {
		color: #94a3b8;
		text-decoration: none;
		font-size: 0.85rem;
		display: flex;
		align-items: center;
		gap: 6px;
	}

	.exit-link:hover {
		color: #c3f53b;
	}

	/* Main content */
	.admin-main {
		flex: 1;
		display: flex;
		flex-direction: column;
		overflow: hidden;
	}

	.admin-topbar {
		height: 64px;
		background: #13171d;
		border-bottom: 1px solid #242b35;
		display: flex;
		align-items: center;
		justify-content: space-between;
		padding: 0 24px;
	}

	.topbar-left {
		display: flex;
		align-items: center;
		gap: 14px;
	}

	.page-title {
		font-size: 1.25rem;
		font-weight: 700;
		color: #fff;
		margin: 0;
	}

	.live-indicator {
		font-size: 0.65rem;
		font-weight: 700;
		letter-spacing: 0.08em;
		padding: 2px 6px;
		background: rgba(195, 245, 59, 0.1);
		color: #c3f53b;
		border: 1px solid rgba(195, 245, 59, 0.25);
		border-radius: 4px;
	}

	.topbar-right {
		display: flex;
		align-items: center;
		gap: 16px;
	}

	.health-pill {
		display: flex;
		align-items: center;
		gap: 6px;
		padding: 4px 10px;
		border-radius: 20px;
		font-size: 0.72rem;
		font-weight: 700;
		background: #1a222d;
		border: 1px solid #283547;
	}

	.health-pill.healthy .status-dot {
		background: #10b981;
		box-shadow: 0 0 6px #10b981;
	}

	.health-pill.degraded .status-dot {
		background: #f59e0b;
		box-shadow: 0 0 6px #f59e0b;
	}

	.status-dot {
		width: 8px;
		height: 8px;
		border-radius: 50%;
	}

	.user-chip {
		font-size: 0.85rem;
		color: #94a3b8;
	}

	.admin-body {
		flex: 1;
		padding: 24px;
		overflow-y: auto;
	}

	.alert-box {
		margin: 0 24px 16px 24px;
		padding: 12px 16px;
		border-radius: 6px;
		display: flex;
		align-items: center;
		gap: 12px;
	}

	.error-alert {
		background: rgba(239, 68, 68, 0.15);
		border: 1px solid rgba(239, 68, 68, 0.3);
		color: #fca5a5;
	}

	.success-alert {
		background: rgba(16, 185, 129, 0.15);
		border: 1px solid rgba(16, 185, 129, 0.3);
		color: #6ee7b7;
	}

	.alert-content {
		flex: 1;
		font-size: 0.88rem;
	}

	.alert-close {
		background: transparent;
		border: none;
		color: inherit;
		cursor: pointer;
		font-size: 1.2rem;
	}

	/* Cards and Tables */
	.card {
		background: #14181f;
		border: 1px solid #242b35;
		border-radius: 8px;
		padding: 20px;
	}

	.metrics-grid {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
		gap: 16px;
	}

	.metric-card {
		background: #14181f;
		border: 1px solid #242b35;
		border-radius: 8px;
		padding: 18px;
	}

	.metric-label {
		font-size: 0.72rem;
		font-weight: 700;
		color: #64748b;
		letter-spacing: 0.05em;
	}

	.metric-val {
		font-size: 2rem;
		font-weight: 800;
		color: #fff;
		margin: 8px 0;
	}

	.metric-sub {
		font-size: 0.78rem;
		color: #94a3b8;
	}

	.text-acid {
		color: #c3f53b;
	}

	.text-cyan {
		color: #38bdf8;
	}

	.panel-header {
		display: flex;
		align-items: center;
		justify-content: space-between;
		margin-bottom: 16px;
	}

	.panel-header h3 {
		margin: 0;
		font-size: 1.1rem;
		font-weight: 700;
		color: #fff;
	}

	.filter-bar {
		display: flex;
		align-items: center;
		gap: 12px;
	}

	.search-input, .filter-select {
		background: #0d0f12;
		border: 1px solid #2b3543;
		border-radius: 6px;
		padding: 8px 12px;
		color: #fff;
		font-size: 0.88rem;
	}

	.search-input {
		flex: 1;
		max-width: 380px;
	}

	/* Data Table */
	.table-container {
		overflow-x: auto;
	}

	.data-table {
		width: 100%;
		border-collapse: collapse;
		font-size: 0.88rem;
	}

	.data-table th {
		text-align: left;
		padding: 12px 14px;
		border-bottom: 1px solid #242b35;
		color: #64748b;
		font-weight: 600;
		font-size: 0.75rem;
		letter-spacing: 0.05em;
		text-transform: uppercase;
	}

	.data-table td {
		padding: 14px;
		border-bottom: 1px solid #1c222b;
		color: #cbd5e1;
	}

	.row-suspended td {
		opacity: 0.6;
		background: rgba(239, 68, 68, 0.03);
	}

	.cell-title {
		font-weight: 600;
		color: #fff;
	}

	.cell-sub {
		font-size: 0.75rem;
		color: #64748b;
		margin-top: 2px;
	}

	.text-mono {
		font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
		font-size: 0.82rem;
	}

	/* Badges */
	.badge-role {
		font-size: 0.7rem;
		font-weight: 700;
		padding: 2px 8px;
		border-radius: 4px;
	}

	.role-owner {
		background: rgba(195, 245, 59, 0.15);
		color: #c3f53b;
		border: 1px solid rgba(195, 245, 59, 0.3);
	}

	.role-admin {
		background: rgba(56, 189, 248, 0.15);
		color: #38bdf8;
		border: 1px solid rgba(56, 189, 248, 0.3);
	}

	.role-user {
		background: #1e2633;
		color: #94a3b8;
		border: 1px solid #2c384a;
	}

	.badge-suspended {
		background: rgba(239, 68, 68, 0.15);
		color: #ef4444;
		border: 1px solid rgba(239, 68, 68, 0.3);
		padding: 2px 6px;
		border-radius: 4px;
		font-size: 0.7rem;
		font-weight: 700;
	}

	.badge-active {
		background: rgba(16, 185, 129, 0.15);
		color: #10b981;
		border: 1px solid rgba(16, 185, 129, 0.3);
		padding: 2px 6px;
		border-radius: 4px;
		font-size: 0.7rem;
		font-weight: 700;
	}

	.badge-status {
		padding: 2px 6px;
		border-radius: 4px;
		font-size: 0.7rem;
		font-weight: 700;
	}

	.status-success, .status-completed, .status-healthy {
		background: rgba(16, 185, 129, 0.15);
		color: #10b981;
	}

	.status-rendering, .status-queued {
		background: rgba(56, 189, 248, 0.15);
		color: #38bdf8;
	}

	.status-failed, .status-error, .status-unavailable {
		background: rgba(239, 68, 68, 0.15);
		color: #ef4444;
	}

	.status-degraded {
		background: rgba(245, 158, 11, 0.15);
		color: #f59e0b;
	}

	/* Buttons */
	.btn-primary {
		background: #c3f53b;
		color: #0d0f12;
		font-weight: 700;
		border: none;
		padding: 8px 16px;
		border-radius: 6px;
		cursor: pointer;
		font-size: 0.85rem;
	}

	.btn-secondary {
		background: #1e2633;
		color: #cbd5e1;
		border: 1px solid #2b3543;
		padding: 8px 14px;
		border-radius: 6px;
		cursor: pointer;
		font-size: 0.85rem;
	}

	.btn-danger {
		background: #dc2626;
		color: #fff;
		border: none;
		padding: 8px 14px;
		border-radius: 6px;
		cursor: pointer;
		font-weight: 600;
		font-size: 0.85rem;
	}

	.btn-success {
		background: #10b981;
		color: #fff;
		border: none;
		padding: 8px 14px;
		border-radius: 6px;
		cursor: pointer;
		font-weight: 600;
		font-size: 0.85rem;
	}

	.btn-ghost {
		background: transparent;
		color: #94a3b8;
		border: 1px solid #242b35;
		padding: 8px 14px;
		border-radius: 6px;
		cursor: pointer;
		font-size: 0.85rem;
	}

	.btn-small {
		padding: 4px 8px;
		font-size: 0.75rem;
		border-radius: 4px;
		cursor: pointer;
	}

	.btn-text {
		background: transparent;
		border: none;
		color: #c3f53b;
		cursor: pointer;
		font-size: 0.85rem;
	}

	.action-buttons {
		display: flex;
		gap: 6px;
	}

	/* AI Grid */
	.ai-capability-grid {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
		gap: 16px;
		margin-top: 16px;
	}

	.ai-card {
		background: #0f1318;
		border: 1px solid #242b35;
		border-radius: 8px;
		padding: 16px;
	}

	.ai-card.disabled {
		opacity: 0.6;
		border-color: #1e2530;
	}

	.ai-card-header {
		display: flex;
		align-items: center;
		justify-content: space-between;
		margin-bottom: 12px;
	}

	.ai-name {
		font-weight: 700;
		color: #fff;
	}

	.ai-id {
		font-size: 0.72rem;
		color: #64748b;
	}

	.ai-specs {
		display: flex;
		flex-direction: column;
		gap: 6px;
		font-size: 0.8rem;
		color: #94a3b8;
		border-top: 1px solid #1a212b;
		padding-top: 10px;
	}

	.spec-row {
		display: flex;
		justify-content: space-between;
	}

	/* Toggle Switch */
	.switch {
		position: relative;
		display: inline-block;
		width: 44px;
		height: 24px;
	}

	.switch input {
		opacity: 0;
		width: 0;
		height: 0;
	}

	.slider {
		position: absolute;
		cursor: pointer;
		top: 0;
		left: 0;
		right: 0;
		bottom: 0;
		background-color: #242b35;
		transition: .2s;
		border-radius: 24px;
	}

	.slider:before {
		position: absolute;
		content: "";
		height: 18px;
		width: 18px;
		left: 3px;
		bottom: 3px;
		background-color: white;
		transition: .2s;
		border-radius: 50%;
	}

	input:checked + .slider {
		background-color: #c3f53b;
	}

	input:checked + .slider:before {
		transform: translateX(20px);
		background-color: #0d0f12;
	}

	/* Health Grid */
	.health-grid {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
		gap: 16px;
		margin-top: 16px;
	}

	.health-card {
		background: #0f1318;
		border: 1px solid #242b35;
		border-radius: 8px;
		padding: 18px;
	}

	.health-header {
		display: flex;
		justify-content: space-between;
		align-items: center;
		margin-bottom: 10px;
	}

	.health-title {
		font-weight: 700;
		color: #fff;
		font-size: 0.95rem;
	}

	.health-latency {
		font-size: 0.82rem;
		color: #94a3b8;
		margin-bottom: 4px;
	}

	.health-msg {
		font-size: 0.78rem;
		color: #64748b;
	}

	/* Modal */
	.modal-backdrop {
		position: fixed;
		top: 0;
		left: 0;
		right: 0;
		bottom: 0;
		background: rgba(0, 0, 0, 0.75);
		backdrop-filter: blur(4px);
		display: flex;
		align-items: center;
		justify-content: center;
		z-index: 1000;
	}

	.modal-box {
		background: #14181f;
		border: 1px solid #2c384a;
		border-radius: 10px;
		padding: 24px;
		width: 100%;
		max-width: 480px;
	}

	.modal-box h3 {
		margin-top: 0;
		color: #fff;
	}

	.form-group {
		display: flex;
		flex-direction: column;
		gap: 6px;
	}

	.form-group label {
		font-size: 0.8rem;
		color: #94a3b8;
	}

	.form-group input, .form-group textarea, .form-group select {
		background: #0d0f12;
		border: 1px solid #2c384a;
		border-radius: 6px;
		padding: 10px;
		color: #fff;
		font-size: 0.88rem;
	}

	.form-group textarea {
		min-height: 80px;
		resize: vertical;
	}

	.modal-actions {
		display: flex;
		justify-content: flex-end;
		gap: 10px;
		margin-top: 20px;
	}

	.mt-2 { margin-top: 8px; }
	.mt-4 { margin-top: 16px; }
	.mt-6 { margin-top: 24px; }
	.ml-auto { margin-left: auto; }
</style>
