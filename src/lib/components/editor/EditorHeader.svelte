<script lang="ts">
	import { editor } from '$lib/stores/editorStore.svelte';
	import { auth } from '$lib/stores/authStore.svelte';
	import { tour } from '$lib/stores/tourStore.svelte';
	import { ingest } from '$lib/stores/ingestStore.svelte';
	import { system } from '$lib/stores/systemStore.svelte';
	import { formatTimecode } from '$lib/utils/audioWaveform';
	import Logo from '$lib/components/Logo.svelte';
	import {
		ArrowLeft, Download, Layers, ShieldCheck, Sparkles, FolderOpen, Bot,
		UploadCloud, Flame, Type, History, RefreshCw, Wand2, Sliders,
		Undo2, Redo2, Save, Check, PanelRight, ChevronDown, LogOut, User
	} from 'lucide-svelte';

	interface Props {
		onExportClick: () => void;
	}

	let { onExportClick }: Props = $props();
	let aiToolsOpen = $state(false);
	let accountMenuOpen = $state(false);
</script>

<svelte:window onkeydown={(e) => { if (e.key === 'Escape') { aiToolsOpen = false; accountMenuOpen = false; } }} />

<header class="editor-header">
	<!-- Left: Back Navigation, Project Title, Undo/Redo & Save Sync -->
	<div class="header-left">
		<a href="/workspace" class="back-link" title="Return to Workspace">
			<ArrowLeft size={15} />
			<Logo size="sm" showWordmark={true} />
		</a>

		<div class="project-identity">
			<input
				type="text"
				bind:value={editor.projectName}
				oninput={() => editor.triggerAutosave()}
				class="project-title-input"
				aria-label="Project Title"
				placeholder="Project Title"
				title="Click to rename project"
			/>

			<!-- Undo & Redo Toolbar Actions -->
			<div class="undo-redo-cluster">
				<button
					type="button"
					class="tb-action-btn"
					disabled={!editor.canUndo}
					onclick={() => editor.undo()}
					title="Undo (Ctrl+Z)"
					aria-label="Undo"
				>
					<Undo2 size={13} />
				</button>
				<button
					type="button"
					class="tb-action-btn"
					disabled={!editor.canRedo}
					onclick={() => editor.redo()}
					title="Redo (Ctrl+Shift+Z)"
					aria-label="Redo"
				>
					<Redo2 size={13} />
				</button>
			</div>

			<!-- Direct Cloud Save / Sync Button -->
			<button
				type="button"
				class="save-sync-btn"
				class:is-saving={editor.isSaving || editor.syncStatus === 'saving'}
				class:is-dirty={editor.syncStatus === 'dirty'}
				class:is-synced={editor.syncStatus === 'synced'}
				class:is-error={editor.syncStatus === 'error'}
				onclick={() => editor.backendProjectId ? editor.saveToBackend() : editor.initOrConnectBackendProject()}
				title={editor.syncStatus === 'error' ? (editor.syncErrorMessage || 'Backend sync failed') : 'Save timeline state to backend (Ctrl+S)'}
				aria-label="Save timeline"
			>
				{#if editor.isSaving || editor.syncStatus === 'saving'}
					<RefreshCw size={11} class="spin-icon text-sky" />
					<span>Saving…</span>
				{:else if editor.syncStatus === 'dirty'}
					<Save size={11} class="text-amber" />
					<span>Save*</span>
				{:else if editor.syncStatus === 'error'}
					<Save size={11} class="text-amber" />
					<span>Sync Error</span>
				{:else if editor.syncStatus === 'synced'}
					<Check size={11} class="text-lime" />
					<span>Saved</span>
				{:else}
					<Save size={11} />
					<span>Local</span>
				{/if}
			</button>

			{#if editor.isRestoredFromAutosave}
				<span class="pill-autosave" title="Session recovered from local browser storage">AUTOSAVED</span>
			{/if}

			{#if editor.backendProjectId}
				<button
					type="button"
					class="pill-version-badge"
					class:sync-synced={editor.syncStatus === 'synced'}
					class:sync-saving={editor.syncStatus === 'saving'}
					class:sync-dirty={editor.syncStatus === 'dirty'}
					class:sync-conflict={editor.syncStatus === 'conflict'}
					class:sync-error={editor.syncStatus === 'error'}
					onclick={() => editor.openVersionHistory()}
					title="Project Version v{editor.backendVersionNumber} ({editor.syncStatus.toUpperCase()}) — Click for Version History"
				>
					<History size={11} />
					<span>v{editor.backendVersionNumber}</span>
					<span class="sync-dot"></span>
				</button>
			{/if}
		</div>
	</div>

	<!-- Center: Precision Master Timecode, Aspect Presets & Quality Selector -->
	<div class="header-center">
		<div class="timecode-master">
			<span class="tc-label">TC</span>
			<span class="tc-digits">{formatTimecode(editor.currentTime, editor.currentClip?.fps || 30)}</span>
			<span class="tc-divider">/</span>
			<span class="tc-duration">{formatTimecode(editor.duration, editor.currentClip?.fps || 30)}</span>
		</div>

		<div class="quick-aspect-group" role="radiogroup" aria-label="Quick Aspect Ratio" data-tour="aspect-toggles">
			<button
				type="button"
				class="aspect-btn"
				class:active={editor.framing.aspectRatio === '9:16'}
				onclick={() => editor.setAspect('9:16')}
				title="9:16 Vertical Short (TikTok/Reels/Shorts)"
			>
				9:16
			</button>
			<button
				type="button"
				class="aspect-btn"
				class:active={editor.framing.aspectRatio === '16:9'}
				onclick={() => editor.setAspect('16:9')}
				title="16:9 Cinema Landscape"
			>
				16:9
			</button>
			<button
				type="button"
				class="aspect-btn"
				class:active={editor.framing.aspectRatio === '1:1'}
				onclick={() => editor.setAspect('1:1')}
				title="1:1 Square Feed"
			>
				1:1
			</button>
		</div>

		<!-- Preview Quality Selector -->
		<div class="preview-quality-cluster" role="radiogroup" aria-label="Preview Quality">
			<span class="pq-label">Quality:</span>
			<button
				type="button"
				class="pq-btn"
				class:active={editor.previewQuality === 'full'}
				onclick={() => editor.setPreviewQuality('full')}
				title="Full resolution preview (Original proxy/source)"
			>
				Full
			</button>
			<button
				type="button"
				class="pq-btn"
				class:active={editor.previewQuality === 'half'}
				onclick={() => editor.setPreviewQuality('half')}
				title="Half resolution (1/2) for faster playback on laptops"
			>
				1/2
			</button>
			<button
				type="button"
				class="pq-btn"
				class:active={editor.previewQuality === 'quarter'}
				onclick={() => editor.setPreviewQuality('quarter')}
				title="Quarter resolution (1/4) for high scrub speeds"
			>
				1/4
			</button>
		</div>
	</div>

	<!-- Right: AI Copilot, Tools Dropdown, Panel Toggles, Export & Account -->
	<div class="header-right">
		<button
			type="button"
			class="ai-planner-btn"
			onclick={() => editor.openAiPanel()}
			title="Open AI Timeline Copilot (Natural-Language Operations) [Ctrl+K]"
		>
			<Sparkles size={13} class="sparkles-icon" />
			<span>COPILOT</span>
		</button>

		<div class="header-dropdown-wrap">
			<button
				type="button"
				class="workflows-nav-btn"
				onclick={() => { aiToolsOpen = !aiToolsOpen; accountMenuOpen = false; }}
				aria-expanded={aiToolsOpen}
				title="AI Workflows, Finishing & Search"
			>
				<Wand2 size={13} class="wand-glow-icon" />
				<span class="hide-compact">AI TOOLS</span>
				<ChevronDown size={12} />
			</button>

			{#if aiToolsOpen}
				<div class="header-popover" role="menu">
					<button type="button" class="popover-item" onclick={() => { aiToolsOpen = false; editor.openWorkflowsModal(); }}>
						<Wand2 size={13} />
						<span>Intelligent Workflows</span>
					</button>
					<button type="button" class="popover-item" onclick={() => { aiToolsOpen = false; editor.openFinishingModal(); }}>
						<Sliders size={13} />
						<span>Finishing & Audio QA</span>
					</button>
					<button type="button" class="popover-item" onclick={() => { aiToolsOpen = false; editor.openIntelligenceModal(); }}>
						<Layers size={13} />
						<span>Media & Scene Search</span>
					</button>
				</div>
			{/if}
		</div>

		<button
			type="button"
			class="bin-toggle-btn"
			class:active={editor.isClipBinOpen}
			onclick={() => (editor.isClipBinOpen = !editor.isClipBinOpen)}
			title="Toggle Clip Bin & Media Library"
		>
			<FolderOpen size={14} />
			<span class="hide-compact">MEDIA ({editor.libraryClips.length})</span>
		</button>

		<button
			type="button"
			class="bin-toggle-btn"
			class:active={editor.isInspectorOpen}
			onclick={() => (editor.isInspectorOpen = !editor.isInspectorOpen)}
			title="Toggle Right Inspector Panel"
		>
			<PanelRight size={14} />
		</button>

		<button
			type="button"
			class="btn-primary export-btn"
			onclick={onExportClick}
			data-tour="export-btn"
			title="Export and render finished video"
		>
			<Download size={14} />
			<span>EXPORT</span>
		</button>

		<div class="header-dropdown-wrap">
			<button
				type="button"
				class="account-pill-btn"
				onclick={() => { accountMenuOpen = !accountMenuOpen; aiToolsOpen = false; }}
				aria-expanded={accountMenuOpen}
				aria-label="Account Menu"
				title={auth.user?.email || 'Account Menu'}
			>
				<span class="account-avatar">{auth.userInitials}</span>
				<ChevronDown size={11} />
			</button>

			{#if accountMenuOpen}
				<div class="header-popover account-popover" role="menu">
					<div class="account-popover-meta">
						<span class="account-email">{auth.user?.email || 'Signed In'}</span>
						<span class="account-quota">{auth.storageUsedFormatted} / {auth.storageQuotaFormatted}</span>
					</div>
					<a href="/workspace" class="popover-item" onclick={() => (accountMenuOpen = false)}>
						<Layers size={13} />
						<span>Projects Workspace</span>
					</a>
					<a href="/settings" class="popover-item" onclick={() => (accountMenuOpen = false)}>
						<User size={13} />
						<span>Account Settings</span>
					</a>
					<button
						type="button"
						class="popover-item danger"
						onclick={() => { accountMenuOpen = false; auth.logout('/login'); }}
					>
						<LogOut size={13} />
						<span>Sign Out</span>
					</button>
				</div>
			{/if}
		</div>
	</div>
</header>

<style>
	.editor-header {
		height: 48px;
		background: #09090d;
		border-bottom: 1px solid var(--border-medium);
		padding: 0 0.75rem;
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 0.5rem;
		user-select: none;
		position: relative;
		z-index: var(--z-header);
		width: 100%;
		max-width: 100vw;
		overflow: visible;
		flex-shrink: 0;
	}

	.header-dropdown-wrap {
		position: relative;
	}

	.header-popover {
		position: absolute;
		top: calc(100% + 6px);
		right: 0;
		min-width: 210px;
		background: #101017;
		border: 1px solid var(--border-medium);
		border-radius: var(--radius-sm);
		box-shadow: var(--shadow-modal);
		padding: 0.35rem;
		display: flex;
		flex-direction: column;
		gap: 2px;
		z-index: var(--z-dropdown);
	}

	.account-popover-meta {
		padding: 0.45rem 0.6rem;
		border-bottom: 1px solid var(--border-subtle);
		margin-bottom: 0.25rem;
		display: flex;
		flex-direction: column;
		gap: 2px;
	}

	.account-email {
		font-size: 0.75rem;
		color: var(--text-primary);
		font-weight: 600;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.account-quota {
		font-family: var(--font-mono);
		font-size: 0.65rem;
		color: var(--text-secondary);
	}

	.popover-item {
		display: flex;
		align-items: center;
		gap: 0.55rem;
		width: 100%;
		padding: 0.45rem 0.6rem;
		background: transparent;
		border: none;
		border-radius: var(--radius-xs);
		color: var(--text-secondary);
		font-family: var(--font-sans);
		font-size: 0.76rem;
		text-decoration: none;
		cursor: pointer;
		text-align: left;
		transition: background 0.12s ease, color 0.12s ease;
	}

	.popover-item:hover {
		background: var(--bg-surface-active);
		color: var(--text-primary);
	}

	.popover-item.danger {
		color: #ff6b81;
	}

	.popover-item.danger:hover {
		background: rgba(255, 71, 87, 0.12);
	}

	.account-pill-btn {
		display: inline-flex;
		align-items: center;
		gap: 0.35rem;
		height: 30px;
		padding: 0 0.5rem 0 0.25rem;
		background: #14141d;
		border: 1px solid var(--border-medium);
		border-radius: var(--radius-sm);
		color: var(--text-primary);
		cursor: pointer;
	}

	.account-avatar {
		width: 22px;
		height: 22px;
		border-radius: 3px;
		background: var(--color-lime-dim);
		border: 1px solid var(--color-lime-border);
		color: var(--color-lime);
		font-family: var(--font-mono);
		font-size: 0.65rem;
		font-weight: 700;
		display: flex;
		align-items: center;
		justify-content: center;
	}

	@media (max-width: 1500px) {
		.header-left {
			gap: 0.4rem;
			min-width: 0;
		}
		.header-center {
			gap: 0.35rem;
			min-width: 0;
		}
		.header-right {
			gap: 0.3rem;
			min-width: 0;
		}
		.project-title-input {
			width: 95px;
			max-width: 95px;
		}
		.timecode-master,
		.preview-quality-group {
			display: none;
		}
	}

	@media (max-width: 1200px) {
		.hide-compact {
			display: none;
		}
	}

	@media (max-width: 1024px) {
		.header-center,
		.history-actions,
		.pill-version-badge,
		.project-identity {
			display: none;
		}
		.back-link :global(.wordmark-wrap),
		.back-link :global(.logo-wordmark) {
			display: none;
		}
		.editor-header {
			padding: 0 0.45rem;
		}
		.ai-planner-btn span,
		.export-btn span {
			display: none;
		}
	}

	@media (max-width: 640px) {
		.save-sync-btn span,
		.workflows-nav-btn {
			display: none;
		}
	}

	.header-right :global(button),
	.header-left :global(button) {
		white-space: nowrap;
		flex-shrink: 0;
	}

	.header-left {
		display: flex;
		align-items: center;
		gap: 1rem;
	}

	.back-link {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		text-decoration: none;
		color: var(--text-secondary);
		padding: 3px 8px;
		background: #121218;
		border: 1px solid var(--border-subtle);
		border-radius: var(--radius-xs);
		transition: all 0.15s ease;
	}

	.back-link:hover {
		color: var(--color-lime);
		border-color: var(--color-lime);
	}

	.project-identity {
		display: flex;
		align-items: center;
		gap: 0.5rem;
	}

	.project-title-input {
		background: transparent;
		border: 1px solid transparent;
		color: var(--text-primary);
		font-family: var(--font-sans);
		font-size: 0.8125rem;
		font-weight: 700;
		padding: 2px 6px;
		border-radius: var(--radius-xs);
		width: 180px;
		transition: border-color 0.15s ease;
	}

	.project-title-input:hover, .project-title-input:focus {
		background: #101016;
		border-color: var(--border-medium);
		outline: none;
	}

	.pill-autosave {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		letter-spacing: 0.08em;
		padding: 2px 6px;
		border-radius: var(--radius-xs);
		background: rgba(212, 255, 0, 0.08);
		color: var(--color-lime);
		border: 1px solid rgba(212, 255, 0, 0.25);
		font-weight: 600;
	}

	.undo-redo-cluster {
		display: inline-flex;
		align-items: center;
		background: #111118;
		border: 1px solid var(--border-subtle);
		border-radius: var(--radius-xs);
		padding: 1px;
	}

	.tb-action-btn {
		display: flex;
		align-items: center;
		justify-content: center;
		width: 24px;
		height: 22px;
		background: transparent;
		border: none;
		border-radius: 3px;
		color: var(--text-secondary);
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.tb-action-btn:hover:not(:disabled) {
		background: rgba(255, 255, 255, 0.08);
		color: var(--text-primary);
	}

	.tb-action-btn:disabled {
		opacity: 0.35;
		cursor: not-allowed;
	}

	.save-sync-btn {
		display: inline-flex;
		align-items: center;
		gap: 0.35rem;
		font-family: var(--font-mono);
		font-size: 0.625rem;
		font-weight: 600;
		padding: 3px 8px;
		background: #111118;
		border: 1px solid var(--border-subtle);
		border-radius: var(--radius-xs);
		color: var(--text-secondary);
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.save-sync-btn:hover {
		border-color: var(--color-lime);
		color: var(--text-primary);
		background: #14141f;
	}

	.save-sync-btn.is-dirty {
		border-color: rgba(234, 179, 8, 0.4);
		color: #facc15;
	}

	.save-sync-btn.is-saving {
		border-color: rgba(56, 189, 248, 0.4);
		color: #38bdf8;
	}

	.save-sync-btn.is-synced {
		border-color: rgba(34, 197, 94, 0.3);
		color: #4ade80;
	}

	:global(.text-lime) {
		color: var(--color-lime);
	}

	:global(.text-amber) {
		color: #facc15;
	}

	:global(.text-sky) {
		color: #38bdf8;
	}

	.preview-quality-cluster {
		display: inline-flex;
		align-items: center;
		gap: 3px;
		background: #111118;
		border: 1px solid var(--border-subtle);
		border-radius: var(--radius-xs);
		padding: 2px 4px;
	}

	.pq-label {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		color: var(--text-dim);
		padding: 0 4px;
		text-transform: uppercase;
		letter-spacing: 0.05em;
	}

	.pq-btn {
		font-family: var(--font-mono);
		font-size: 0.6rem;
		font-weight: 600;
		padding: 2px 6px;
		background: transparent;
		border: none;
		border-radius: 2px;
		color: var(--text-secondary);
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.pq-btn:hover {
		color: var(--text-primary);
		background: rgba(255, 255, 255, 0.05);
	}

	.pq-btn.active {
		background: var(--color-lime);
		color: #050507;
		font-weight: 700;
	}

	.pill-version-badge {
		display: inline-flex;
		align-items: center;
		gap: 0.35rem;
		font-family: var(--font-mono);
		font-size: 0.6rem;
		font-weight: 600;
		padding: 2px 7px;
		border-radius: var(--radius-xs);
		background: #111118;
		border: 1px solid var(--border-subtle);
		color: var(--text-secondary);
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.pill-version-badge:hover {
		border-color: var(--color-lime);
		color: var(--text-primary);
		background: #151520;
	}

	.sync-dot {
		width: 4px;
		height: 4px;
		border-radius: 50%;
		background: var(--text-dim);
	}

	.pill-version-badge.sync-synced {
		border-color: rgba(34, 197, 94, 0.35);
		color: #4ade80;
	}
	.pill-version-badge.sync-synced .sync-dot {
		background: #4ade80;
		box-shadow: 0 0 6px rgba(74, 222, 128, 0.6);
	}

	.pill-version-badge.sync-saving {
		border-color: rgba(56, 189, 248, 0.35);
		color: #38bdf8;
	}
	.pill-version-badge.sync-saving .sync-dot {
		background: #38bdf8;
		animation: pulse 1s infinite;
	}

	.pill-version-badge.sync-dirty {
		border-color: rgba(234, 179, 8, 0.35);
		color: #facc15;
	}
	.pill-version-badge.sync-dirty .sync-dot {
		background: #facc15;
	}

	.pill-version-badge.sync-conflict {
		border-color: rgba(239, 68, 68, 0.5);
		color: #f87171;
		background: rgba(239, 68, 68, 0.1);
	}
	.pill-version-badge.sync-conflict .sync-dot {
		background: #f87171;
	}

	.pill-version-badge.sync-error {
		border-color: rgba(239, 68, 68, 0.35);
		color: #ef4444;
	}
	.pill-version-badge.sync-error .sync-dot {
		background: #ef4444;
	}

	.pill-active-job {
		display: inline-flex;
		align-items: center;
		gap: 0.35rem;
		background: rgba(168, 85, 247, 0.12);
		border: 1px solid rgba(168, 85, 247, 0.35);
		color: #c084fc;
		font-family: var(--font-mono);
		font-size: 0.6rem;
		font-weight: 600;
		padding: 3px 8px;
		border-radius: var(--radius-xs);
		animation: fadeIn 0.2s ease-in;
	}

	:global(.spin-icon) {
		animation: spin 1.2s linear infinite;
	}

	@keyframes spin {
		from { transform: rotate(0deg); }
		to { transform: rotate(360deg); }
	}

	/* Center */
	.header-center {
		display: flex;
		align-items: center;
		gap: 1rem;
	}

	.timecode-master {
		display: flex;
		align-items: baseline;
		gap: 0.35rem;
		background: #030305;
		border: 1px solid var(--border-subtle);
		padding: 3px 10px;
		border-radius: var(--radius-xs);
		font-family: var(--font-mono);
		font-size: 0.875rem;
	}

	.tc-label {
		font-size: 0.5625rem;
		color: var(--color-lime);
		font-weight: 700;
	}

	.tc-digits {
		color: var(--color-lime);
		font-weight: 700;
		letter-spacing: 0.05em;
	}

	.tc-divider, .tc-duration {
		color: var(--text-dim);
		font-size: 0.75rem;
	}

	.quick-aspect-group {
		display: flex;
		gap: 2px;
		background: #111118;
		border: 1px solid var(--border-subtle);
		border-radius: var(--radius-xs);
		padding: 2px;
	}

	.aspect-btn {
		background: transparent;
		border: none;
		color: var(--text-secondary);
		font-family: var(--font-mono);
		font-size: 0.625rem;
		font-weight: 600;
		padding: 2px 7px;
		border-radius: var(--radius-xs);
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.aspect-btn:hover {
		color: var(--text-primary);
	}

	.aspect-btn.active {
		background: var(--color-lime);
		color: #000;
		font-weight: 700;
	}

	/* Right */
	.header-right {
		display: flex;
		align-items: center;
		gap: 0.75rem;
	}

	.ai-planner-btn {
		display: flex;
		align-items: center;
		gap: 0.4rem;
		background: rgba(204, 255, 0, 0.1);
		border: 1px solid rgba(204, 255, 0, 0.4);
		color: var(--color-lime);
		font-family: var(--font-mono);
		font-size: 0.625rem;
		font-weight: 700;
		padding: 4px 10px;
		border-radius: var(--radius-xs);
		cursor: pointer;
		transition: all 0.2s cubic-bezier(0.16, 1, 0.3, 1);
		white-space: nowrap;
	}

	.ai-planner-btn:hover {
		background: var(--color-lime);
		color: #000;
		box-shadow: 0 0 16px rgba(204, 255, 0, 0.5);
		transform: translateY(-1px);
	}

	:global(.sparkles-icon) {
		filter: drop-shadow(0 0 4px var(--color-lime));
	}

	.intelligence-nav-btn {
		display: flex;
		align-items: center;
		gap: 0.4rem;
		background: #111118;
		border: 1px solid var(--border-subtle);
		color: var(--text-primary);
		font-family: var(--font-mono);
		font-size: 0.625rem;
		font-weight: 700;
		padding: 4px 9px;
		border-radius: var(--radius-xs);
		cursor: pointer;
		transition: all 0.15s ease;
		white-space: nowrap;
	}

	.intelligence-nav-btn:hover {
		border-color: var(--color-lime);
		color: var(--color-lime);
	}

	.workflows-nav-btn {
		display: flex;
		align-items: center;
		gap: 0.4rem;
		background: rgba(204, 255, 0, 0.08);
		border: 1px solid rgba(204, 255, 0, 0.3);
		color: var(--color-lime);
		font-family: var(--font-mono);
		font-size: 0.625rem;
		font-weight: 700;
		padding: 4px 9px;
		border-radius: var(--radius-xs);
		cursor: pointer;
		transition: all 0.15s ease;
		white-space: nowrap;
	}

	.workflows-nav-btn:hover {
		background: rgba(204, 255, 0, 0.18);
		border-color: var(--color-lime);
		box-shadow: 0 0 10px rgba(204, 255, 0, 0.25);
	}

	:global(.wand-glow-icon) {
		filter: drop-shadow(0 0 4px var(--color-lime));
	}

	.bin-toggle-btn {
		display: flex;
		align-items: center;
		gap: 0.4rem;
		background: #111118;
		border: 1px solid var(--border-subtle);
		color: var(--text-secondary);
		font-family: var(--font-mono);
		font-size: 0.625rem;
		padding: 4px 8px;
		border-radius: var(--radius-xs);
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.bin-toggle-btn:hover, .bin-toggle-btn.active {
		border-color: var(--color-lime);
		color: var(--color-lime);
		background: var(--color-lime-dim);
	}

	.cluster-pill {
		display: flex;
		align-items: center;
		gap: 0.4rem;
		font-family: var(--font-mono);
		font-size: 0.6rem;
		color: var(--text-secondary);
		background: rgba(255, 255, 255, 0.03);
		border: 1px solid var(--border-subtle);
		padding: 3px 8px;
		border-radius: var(--radius-xs);
		cursor: pointer;
		transition: all 0.15s ease;
		white-space: nowrap;
	}

	.cluster-pill:hover {
		border-color: var(--border-medium);
		color: var(--text-primary);
		background: rgba(255, 255, 255, 0.06);
	}

	.cluster-pill.hw-accel {
		border-color: rgba(212, 255, 0, 0.3);
		color: var(--color-lime);
	}

	.pulse-dot {
		width: 5px;
		height: 5px;
		border-radius: 50%;
		background: #888;
	}

	.cluster-pill.hw-accel .pulse-dot {
		background: var(--color-lime);
		box-shadow: 0 0 6px var(--color-lime);
	}

	.export-btn {
		font-size: 0.8125rem;
		padding: 0.35rem 0.85rem;
		font-weight: 700;
	}

	@media (max-width: 1400px) {
		.ai-planner-btn span,
		.intelligence-nav-btn span,
		.workflows-nav-btn span {
			display: none;
		}
		.project-title-input {
			width: 140px;
		}
	}

	@media (max-width: 1200px) {
		.cluster-pill {
			display: none;
		}
		.project-title-input {
			width: 110px;
		}
		.preview-quality-cluster {
			display: none;
		}
		.ai-planner-btn span,
		.intelligence-nav-btn span,
		.workflows-nav-btn span,
		.bin-toggle-btn span {
			display: none;
		}
	}

	@media (max-width: 900px) {
		.cluster-pill, .pill-autosave {
			display: none;
		}
		.quick-aspect-group {
			display: none;
		}
	}
</style>
