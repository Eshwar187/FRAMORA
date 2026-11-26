<script lang="ts">
	import { editor } from '$lib/stores/editorStore.svelte';
	import { ingest } from '$lib/stores/ingestStore.svelte';
	import type { VideoClip, HighlightClip } from '$lib/types/editor';
	import { formatDuration } from '$lib/utils/audioWaveform';
	import { 
		FolderOpen, UploadCloud, Film, Flame, Sparkles, 
		Check, Plus, Clock, Video, X, Search, RefreshCw
	} from 'lucide-svelte';

	let activeBinTab = $state<'library' | 'highlights'>('library');
	let importErrorMessage = $state<string | null>(null);
	let searchQuery = $state('');

	let filteredClips = $derived(
		editor.libraryClips.filter((c) => {
			if (!searchQuery.trim()) return true;
			const q = searchQuery.toLowerCase();
			return c.name.toLowerCase().includes(q) || (c.isSample && 'demo reel'.includes(q));
		})
	);

	async function handleFileImport(e: Event) {
		const target = e.target as HTMLInputElement;
		if (target.files && target.files[0]) {
			importErrorMessage = null;
			const res = await editor.importLocalFile(target.files[0]);
			if (!res.success && res.error) {
				importErrorMessage = res.error;
			}
		}
	}
</script>

<aside class="clip-bin-drawer" aria-label="Media Bin & Highlights" data-tour="media-bin">
	<!-- Drawer Header -->
	<div class="bin-header">
		<div class="bin-tabs">
			<button
				type="button"
				class="bin-tab"
				class:active={activeBinTab === 'library'}
				onclick={() => (activeBinTab = 'library')}
			>
				<Film size={13} />
				<span>Footage ({editor.libraryClips.length})</span>
			</button>

			<button
				type="button"
				class="bin-tab"
				class:active={activeBinTab === 'highlights'}
				onclick={() => (activeBinTab = 'highlights')}
			>
				<Flame size={13} class="flame-icon" />
				<span>AI Hooks ({editor.highlights.length})</span>
			</button>
		</div>

		<button
			type="button"
			class="bin-close-btn"
			onclick={() => (editor.isClipBinOpen = false)}
			title="Close Media Bin"
		>
			<X size={14} />
		</button>
	</div>

	<!-- Tab 1: Footage & Import Dropzone -->
	{#if activeBinTab === 'library'}
		<div class="bin-content">
			<!-- Search & Filter Bar -->
			<div class="bin-search-wrap">
				<Search size={13} class="bin-search-icon" />
				<input
					type="text"
					bind:value={searchQuery}
					placeholder="Search media by title..."
					class="bin-search-input"
					aria-label="Filter media assets"
				/>
				{#if searchQuery}
					<button
						type="button"
						class="bin-search-clear"
						onclick={() => (searchQuery = '')}
						aria-label="Clear search"
					>
						<X size={12} />
					</button>
				{/if}
			</div>

			<!-- Import master button (Launches full pipeline modal) -->
			<button
				type="button"
				class="import-drop-pill"
				onclick={() => ingest.openModal()}
			>
				<UploadCloud size={15} class="upload-icon" />
				<span class="import-text">+ Ingest Master Video</span>
			</button>

			<!-- Active Background Processing Jobs -->
			{#if Object.values(editor.activeBackgroundJobs).length > 0}
				<div class="bin-jobs-section">
					{#each Object.values(editor.activeBackgroundJobs) as job}
						<div class="bin-job-card">
							<RefreshCw size={12} class="spin-icon" />
							<div class="bin-job-meta">
								<span class="bin-job-name">{job.job_type}</span>
								<span class="bin-job-progress">{Math.round(job.progress_percent)}%</span>
							</div>
						</div>
					{/each}
				</div>
			{/if}

			{#if importErrorMessage}
				<div class="bin-error-banner" role="alert">
					<span class="bin-error-text">{importErrorMessage}</span>
					<button
						type="button"
						class="bin-error-dismiss"
						onclick={() => (importErrorMessage = null)}
						aria-label="Dismiss error"
					>
						<X size={12} />
					</button>
				</div>
			{/if}

			<!-- Clips list -->
			{#if filteredClips.length === 0}
				<div class="bin-empty-filter">
					<span class="empty-filter-text">No media matches "{searchQuery}"</span>
				</div>
			{:else}
				<div class="clips-stack">
					{#each filteredClips as clip}
						{@const isCurrent = editor.currentClip?.id === clip.id}
						<button
							type="button"
							class="clip-card"
							class:active={isCurrent}
							onclick={() => editor.loadClip(clip)}
						>
							<div class="clip-thumbnail-box">
								<Video size={18} class="clip-icon" />
								<span class="clip-dur-badge">{formatDuration(clip.duration)}</span>
							</div>

							<div class="clip-info">
								<div class="clip-name-text" title={clip.name}>{clip.name}</div>
								<div class="clip-meta-row">
									<span>{clip.width}×{clip.height}</span>
									<span>{clip.fps}fps</span>
									<span>{clip.fileSize}</span>
								</div>
								{#if clip.isSample}
									<span class="sample-tag">Studio Demo Reel</span>
								{/if}
							</div>

							{#if isCurrent}
								<div class="active-badge">
									<Check size={12} />
								</div>
							{/if}
						</button>
					{/each}
				</div>
			{/if}
		</div>

	<!-- Tab 2: AI Highlights -->
	{:else}
		<div class="bin-content">
			<!-- Link to Dedicated AI Review Studio -->
			<a href="/review" class="open-review-studio-btn">
				<Sparkles size={14} />
				<span>Launch AI Review Studio</span>
			</a>

			<div class="highlights-hint">
				<span>Click any hook to jump directly to that timestamp</span>
			</div>

			<div class="highlights-stack">
				{#each editor.highlights as hl}
					<button
						type="button"
						class="highlight-card"
						onclick={() => editor.loadHighlight(hl)}
					>
						<div class="hl-top">
							<div class="score-tag">
								<Flame size={12} class="flame-icon" />
								<span>{hl.viralScore}% VIRAL INTENT</span>
							</div>
							<div class="time-range">
								<Clock size={11} />
								<span>{formatDuration(hl.start)} — {formatDuration(hl.end)}</span>
							</div>
						</div>

						<div class="hl-title">{hl.title}</div>
						<div class="hl-quote">"{hl.hookText}"</div>
						<div class="hl-reason">{hl.retentionReason}</div>
					</button>
				{/each}
			</div>
		</div>
	{/if}
</aside>

<style>
	.clip-bin-drawer {
		width: clamp(232px, 19vw, 276px);
		background: #08080c;
		border-right: 1px solid var(--border-medium);
		display: flex;
		flex-direction: column;
		user-select: none;
		z-index: 15;
		overflow: hidden;
	}

	@media (max-width: 1080px) {
		.clip-bin-drawer {
			width: 240px;
		}
	}

	/* Header */
	.bin-header {
		height: 38px;
		background: #0d0d14;
		border-bottom: 1px solid var(--border-subtle);
		display: flex;
		align-items: center;
		justify-content: space-between;
		padding: 0 0.5rem;
	}

	.bin-tabs {
		display: flex;
		gap: 0.25rem;
	}

	.bin-tab {
		background: transparent;
		border: none;
		border-bottom: 2px solid transparent;
		color: var(--text-secondary);
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		font-weight: 700;
		display: flex;
		align-items: center;
		gap: 0.3rem;
		padding: 6px 8px;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.bin-tab:hover {
		color: var(--text-primary);
	}

	.bin-tab.active {
		color: var(--color-lime);
		border-bottom-color: var(--color-lime);
	}

	:global(.flame-icon) {
		color: var(--color-lime);
	}

	.bin-close-btn {
		width: 22px;
		height: 22px;
		background: transparent;
		border: 1px solid var(--border-subtle);
		color: var(--text-secondary);
		border-radius: var(--radius-xs);
		display: flex;
		align-items: center;
		justify-content: center;
		cursor: pointer;
	}

	.bin-close-btn:hover {
		border-color: var(--border-medium);
		color: var(--text-primary);
	}

	/* Content */
	.bin-content {
		flex: 1;
		padding: 0.75rem;
		display: flex;
		flex-direction: column;
		gap: 0.75rem;
		overflow-y: auto;
	}

	.bin-search-wrap {
		position: relative;
		display: flex;
		align-items: center;
		width: 100%;
	}

	:global(.bin-search-icon) {
		position: absolute;
		left: 8px;
		color: var(--text-dim);
		pointer-events: none;
	}

	.bin-search-input {
		width: 100%;
		height: 28px;
		background: #0f0f16;
		border: 1px solid var(--border-subtle);
		border-radius: var(--radius-xs);
		padding: 0 24px 0 28px;
		color: var(--text-primary);
		font-family: var(--font-sans);
		font-size: 0.75rem;
		transition: border-color 0.15s ease;
	}

	.bin-search-input:focus {
		outline: none;
		border-color: var(--color-lime);
	}

	.bin-search-input::placeholder {
		color: var(--text-dim);
		font-size: 0.7rem;
	}

	.bin-search-clear {
		position: absolute;
		right: 6px;
		background: transparent;
		border: none;
		color: var(--text-dim);
		cursor: pointer;
		display: flex;
		align-items: center;
		padding: 2px;
	}

	.bin-search-clear:hover {
		color: var(--text-primary);
	}

	.bin-jobs-section {
		display: flex;
		flex-direction: column;
		gap: 4px;
	}

	.bin-job-card {
		display: flex;
		align-items: center;
		gap: 8px;
		padding: 6px 8px;
		background: rgba(168, 85, 247, 0.08);
		border: 1px solid rgba(168, 85, 247, 0.3);
		border-radius: var(--radius-xs);
		color: #c084fc;
		font-family: var(--font-mono);
		font-size: 0.65rem;
	}

	.bin-job-meta {
		display: flex;
		justify-content: space-between;
		width: 100%;
	}

	.bin-job-name {
		font-weight: 600;
	}

	.bin-job-progress {
		font-weight: 700;
	}

	.bin-empty-filter {
		padding: 18px 12px;
		text-align: center;
		color: var(--text-dim);
		font-size: 0.75rem;
		border: 1px dashed var(--border-subtle);
		border-radius: var(--radius-xs);
	}

	.open-review-studio-btn {
		display: flex;
		align-items: center;
		justify-content: center;
		gap: 0.45rem;
		background: rgba(212, 255, 0, 0.1);
		border: 1px solid rgba(212, 255, 0, 0.35);
		color: var(--color-lime);
		font-family: var(--font-mono);
		font-size: 0.6875rem;
		font-weight: 800;
		text-decoration: none;
		padding: 8px 12px;
		border-radius: 4px;
		transition: all 0.15s ease;
		letter-spacing: 0.04em;
	}

	.open-review-studio-btn:hover {
		background: var(--color-lime);
		color: #000;
		box-shadow: 0 0 14px rgba(212, 255, 0, 0.35);
	}

	.import-drop-pill {
		display: flex;
		align-items: center;
		justify-content: center;
		gap: 0.4rem;
		padding: 0.65rem 0.5rem;
		background: rgba(212, 255, 0, 0.04);
		border: 1px dashed var(--color-lime-border);
		border-radius: var(--radius-xs);
		color: var(--color-lime);
		font-family: var(--font-mono);
		font-size: 0.625rem;
		font-weight: 700;
		cursor: pointer;
		transition: all 0.15s ease;
		text-align: center;
	}

	.import-drop-pill:hover {
		background: var(--color-lime-dim);
		border-color: var(--color-lime);
	}

	.bin-error-banner {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 0.5rem;
		padding: 0.45rem 0.65rem;
		background: rgba(255, 60, 60, 0.08);
		border: 1px solid rgba(255, 60, 60, 0.3);
		border-radius: var(--radius-xs);
		margin-bottom: 0.5rem;
	}

	.bin-error-text {
		font-family: var(--font-mono);
		font-size: 0.625rem;
		color: #ff7b7b;
		line-height: 1.3;
	}

	.bin-error-dismiss {
		background: none;
		border: none;
		color: #ff7b7b;
		cursor: pointer;
		padding: 2px;
		display: flex;
		align-items: center;
		flex-shrink: 0;
	}

	.bin-error-dismiss:hover {
		color: #fff;
	}

	.clips-stack {
		display: flex;
		flex-direction: column;
		gap: 0.5rem;
	}

	.clip-card {
		background: #0f0f16;
		border: 1px solid var(--border-subtle);
		border-radius: var(--radius-xs);
		padding: 0.6rem;
		display: flex;
		align-items: center;
		gap: 0.6rem;
		cursor: pointer;
		text-align: left;
		position: relative;
		transition: all 0.15s ease;
	}

	.clip-card:hover {
		border-color: var(--border-medium);
		background: #14141e;
	}

	.clip-card.active {
		border-color: var(--color-lime);
		background: rgba(212, 255, 0, 0.04);
	}

	.clip-thumbnail-box {
		width: 44px;
		height: 44px;
		background: #060609;
		border: 1px solid rgba(255, 255, 255, 0.08);
		border-radius: var(--radius-xs);
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		position: relative;
		flex-shrink: 0;
	}

	:global(.clip-icon) {
		color: var(--text-dim);
	}

	.clip-dur-badge {
		position: absolute;
		bottom: 2px;
		right: 2px;
		font-family: var(--font-mono);
		font-size: 0.45rem;
		background: rgba(0, 0, 0, 0.85);
		color: #fff;
		padding: 1px 3px;
		border-radius: 1px;
	}

	.clip-info {
		flex: 1;
		min-width: 0;
	}

	.clip-name-text {
		font-family: var(--font-sans);
		font-size: 0.6875rem;
		font-weight: 600;
		color: var(--text-primary);
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
		line-height: 1.3;
	}

	.clip-meta-row {
		display: flex;
		gap: 0.35rem;
		font-family: var(--font-mono);
		font-size: 0.5rem;
		color: var(--text-muted);
		margin-top: 2px;
	}

	.sample-tag {
		font-family: var(--font-mono);
		font-size: 0.45rem;
		background: rgba(255, 255, 255, 0.05);
		color: var(--color-lime);
		padding: 1px 3px;
		border-radius: 1px;
		display: inline-block;
		margin-top: 2px;
	}

	.active-badge {
		width: 16px;
		height: 16px;
		border-radius: 50%;
		background: var(--color-lime);
		color: #000;
		display: flex;
		align-items: center;
		justify-content: center;
		flex-shrink: 0;
	}

	/* Highlights Tab */
	.highlights-hint {
		font-family: var(--font-mono);
		font-size: 0.5rem;
		color: var(--text-dim);
		border-bottom: 1px solid var(--border-subtle);
		padding-bottom: 0.4rem;
	}

	.highlights-stack {
		display: flex;
		flex-direction: column;
		gap: 0.65rem;
	}

	.highlight-card {
		background: #0f0f16;
		border: 1px solid var(--border-subtle);
		border-radius: var(--radius-xs);
		padding: 0.65rem;
		text-align: left;
		cursor: pointer;
		display: flex;
		flex-direction: column;
		gap: 0.35rem;
		transition: all 0.15s ease;
	}

	.highlight-card:hover {
		border-color: var(--color-lime);
		background: rgba(212, 255, 0, 0.03);
	}

	.hl-top {
		display: flex;
		justify-content: space-between;
		align-items: center;
	}

	.score-tag {
		display: flex;
		align-items: center;
		gap: 0.25rem;
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		font-weight: 700;
		color: var(--color-lime);
	}

	.time-range {
		display: flex;
		align-items: center;
		gap: 0.25rem;
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		color: var(--text-dim);
	}

	.hl-title {
		font-family: var(--font-sans);
		font-size: 0.75rem;
		font-weight: 700;
		color: var(--text-primary);
	}

	.hl-quote {
		font-family: Georgia, serif;
		font-style: italic;
		font-size: 0.6875rem;
		color: var(--text-secondary);
	}

	.hl-reason {
		font-size: 0.5625rem;
		color: var(--text-dim);
		line-height: 1.3;
	}
</style>
