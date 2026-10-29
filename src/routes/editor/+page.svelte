<script lang="ts">
	import { BRAND } from '$lib/config/brand';
	import { DEMO_PROJECTS, ASPECT_RATIOS, CAPTION_STYLES } from '$lib/data/demoData';
	import WaveformVisualizer from '$lib/components/WaveformVisualizer.svelte';
	import Logo from '$lib/components/Logo.svelte';
	import { 
		ArrowLeft, Play, Pause, SkipBack, SkipForward, Maximize, 
		Sliders, Layers, Sparkles, Check, Download, Video, Flame, 
		UploadCloud, RefreshCw, Scissors, Volume2, Type
	} from 'lucide-svelte';

	let activeProjectId = $state(DEMO_PROJECTS[0].id);
	let project = $derived(DEMO_PROJECTS.find(p => p.id === activeProjectId) || DEMO_PROJECTS[0]);

	let isPlaying = $state(false);
	let currentTime = $state(1.4);
	let selectedAspect = $state('9:16');
	let selectedCaptionStyle = $state('hype');
	let showSafeZones = $state(true);
	let showCvBoxes = $state(true);
	let exportModalOpen = $state(false);
	let exportProgress = $state(0);
	let isExporting = $state(false);

	$effect(() => {
		if (!isPlaying) return;
		const interval = setInterval(() => {
			currentTime = currentTime + 0.15;
			if (currentTime > 7.5) {
				currentTime = 0.1;
			}
		}, 150);

		return () => clearInterval(interval);
	});

	let activeWord = $derived(
		project.transcript.find(w => currentTime >= w.start && currentTime <= w.end) || project.transcript[0]
	);

	function startExport() {
		isExporting = true;
		exportProgress = 0;
		exportModalOpen = true;

		const timer = setInterval(() => {
			exportProgress += 12;
			if (exportProgress >= 100) {
				exportProgress = 100;
				isExporting = false;
				clearInterval(timer);
			}
		}, 180);
	}
</script>

<svelte:head>
	<title>{BRAND.name.toUpperCase()} // STUDIO WORKBENCH [v0.9.4]</title>
</svelte:head>

<div class="editor-shell">
	<!-- Studio App Topbar -->
	<header class="editor-topbar">
		<div class="topbar-left">
			<a href="/" class="back-link" title="Return to Overview">
				<ArrowLeft size={16} />
				<Logo size="sm" showWordmark={true} />
			</a>
			<div class="project-indicator">
				<span class="file-name">{project.title}</span>
				<span class="badge-fps">60 FPS</span>
				<span class="badge-raw">RAW MASTER</span>
			</div>
		</div>

		<div class="topbar-center">
			<div class="timecode-box">
				<span class="tc-active">00:0{Math.floor(currentTime)}:{(currentTime % 1 * 60).toFixed(0).padStart(2, '0')}</span>
				<span class="tc-sep">:</span>
				<span class="tc-frames">{String(Math.floor((currentTime % 0.041) * 1000)).padStart(2, '0')}</span>
			</div>
		</div>

		<div class="topbar-right">
			<div class="cluster-status">
				<span class="pulse-dot"></span>
				<span>NVENC CLUSTER: ACTIVE</span>
			</div>
			<button
				type="button"
				class="btn-primary export-action-btn"
				onclick={startExport}
			>
				<Download size={15} />
				<span>Export Short</span>
			</button>
		</div>
	</header>

	<!-- Main Studio Working Surface -->
	<div class="editor-surface">
		<!-- Left Drawer: Project Reels & Ingest -->
		<aside class="editor-sidebar">
			<div class="sidebar-header">
				<span class="mono-tag">// SOURCE INGEST MATRIX</span>
			</div>

			<!-- Quick-load demo source switchers -->
			<div class="sources-list">
				{#each DEMO_PROJECTS as item}
					<button
						type="button"
						class="source-card"
						class:active={item.id === activeProjectId}
						onclick={() => {
							activeProjectId = item.id;
							currentTime = 0.1;
						}}
					>
						<div class="card-top">
							<span class="source-channel">{item.channel}</span>
							<span class="source-dur">{item.rawDuration}</span>
						</div>
						<div class="source-title">{item.title}</div>
						<div class="source-hook-score">
							<Flame size={12} class="flame-icon" />
							<span>{item.viralScore}% VIRAL HOOK</span>
						</div>
					</button>
				{/each}
			</div>

			<!-- Dropzone container -->
			<div class="file-dropzone">
				<UploadCloud size={24} class="drop-icon" />
				<span class="drop-text">DROP 4K / PRORES MASTER</span>
				<span class="drop-hint">H.264, H.265, AV1, ProRes 422</span>
			</div>

			<div class="sidebar-footer">
				<span class="mono-tag">BUILD {BRAND.buildHash}</span>
			</div>
		</aside>

		<!-- Center Stage: Video Re-frame Viewport -->
		<main class="editor-stage">
			<!-- Canvas Header Bar -->
			<div class="stage-toolbar">
				<div class="toolbar-left">
					<span class="mono-label">ASPECT RATIO:</span>
					<div class="aspect-group">
						{#each ASPECT_RATIOS as asp}
							<button
								type="button"
								class="asp-btn"
								class:active={selectedAspect === asp.id}
								onclick={() => (selectedAspect = asp.id)}
							>
								{asp.id}
							</button>
						{/each}
					</div>
				</div>

				<div class="toolbar-right">
					<button
						type="button"
						class="tool-toggle"
						class:active={showSafeZones}
						onclick={() => (showSafeZones = !showSafeZones)}
					>
						SAFE MARGINS
					</button>
					<button
						type="button"
						class="tool-toggle"
						class:active={showCvBoxes}
						onclick={() => (showCvBoxes = !showCvBoxes)}
					>
						CV CROSSHAIRS
					</button>
				</div>
			</div>

			<!-- Viewport Frame Centerpiece -->
			<div class="stage-viewport-area">
				<div
					class="canvas-box"
					class:frame-916={selectedAspect === '9:16'}
					class:frame-11={selectedAspect === '1:1'}
					class:frame-169={selectedAspect === '16:9'}
					class:frame-45={selectedAspect === '4:5'}
				>
					<div class="canvas-screen">
						<div class="canvas-grid-bg"></div>

						<!-- Simulated Speaker Visual with Active Pan Tracking -->
						<div class="viewport-speaker-stage">
							{#if showCvBoxes}
								<div class="cv-target-box">
									<div class="cross-corner tl"></div>
									<div class="cross-corner tr"></div>
									<div class="cross-corner bl"></div>
									<div class="cross-corner br"></div>
									<span class="cv-id-badge">TRACK: {project.speakers[0].name} (99.4%)</span>
								</div>
							{/if}
							<div class="speaker-geom">
								<div class="geom-head"></div>
								<div class="geom-torso"></div>
							</div>
						</div>

						<!-- Platform Safe Margins Overlay -->
						{#if showSafeZones}
							<div class="safe-zones-overlay" aria-hidden="true">
								<div class="top-safe">STATUS BAR (12% MARGIN)</div>
								<div class="bottom-safe">SUBTITLE SAFE ZONE</div>
								<div class="right-safe">UI ICONS</div>
							</div>
						{/if}

						<!-- Rendered Kinetic Subtitles -->
						<div class="kinetic-caption-canvas" class:font-hype={selectedCaptionStyle === 'hype'} class:font-editorial={selectedCaptionStyle === 'editorial'} class:font-mono={selectedCaptionStyle === 'mono'} class:font-box={selectedCaptionStyle === 'box'}>
							<span class="active-word-display">{activeWord?.word || ''}</span>
						</div>
					</div>
				</div>
			</div>

			<!-- Timeline Transport Bar -->
			<div class="stage-timeline">
				<div class="transport-controls">
					<button
						type="button"
						class="btn-icon"
						onclick={() => (currentTime = Math.max(0.1, currentTime - 1.0))}
						aria-label="Seek back"
					>
						<SkipBack size={15} />
					</button>
					<button
						type="button"
						class="btn-play-pause"
						onclick={() => (isPlaying = !isPlaying)}
						aria-label={isPlaying ? 'Pause' : 'Play'}
					>
						{#if isPlaying}
							<Pause size={16} fill="var(--color-lime)" />
						{:else}
							<Play size={16} fill="var(--color-lime)" />
						{/if}
					</button>
					<button
						type="button"
						class="btn-icon"
						onclick={() => (currentTime = Math.min(7.4, currentTime + 1.0))}
						aria-label="Seek forward"
					>
						<SkipForward size={15} />
					</button>

					<div class="timeline-tc-readout">
						<span class="active-val">00:0{Math.floor(currentTime)}:{(currentTime % 1 * 60).toFixed(0).padStart(2, '0')}</span>
						<span class="sep">/</span>
						<span class="total-val">00:07:30</span>
					</div>

					<div class="transport-stats">
						<span class="stat-tag">AUDIO DRIFT: 0.0ms</span>
						<span class="stat-tag lime">HOOK: 98.4%</span>
					</div>
				</div>

				<!-- Multi-Band Waveform -->
				<div class="timeline-waveform-rack">
					<WaveformVisualizer
						waveform={project.waveform}
						isPlaying={isPlaying}
						activePercent={(currentTime / 7.5) * 100}
						height={44}
						onseek={(p) => (currentTime = (p / 100) * 7.5)}
					/>
				</div>
			</div>
		</main>

		<!-- Right Inspector: Transcript Words & Typographic Tuning -->
		<aside class="editor-inspector">
			<div class="inspector-section">
				<div class="section-title-bar">
					<span class="mono-tag">// CAPTION PRESET MATRIX</span>
				</div>
				<div class="presets-stack">
					{#each CAPTION_STYLES as cs}
						<button
							type="button"
							class="preset-selector"
							class:active={selectedCaptionStyle === cs.id}
							onclick={() => (selectedCaptionStyle = cs.id)}
						>
							<span class="p-name">{cs.label}</span>
							<span class="p-preview" style="font-family: {cs.font}; color: {cs.color};">
								CRYSTALS
							</span>
						</button>
					{/each}
				</div>
			</div>

			<div class="inspector-section transcript-inspector">
				<div class="section-title-bar">
					<span class="mono-tag">// TIMESTAMPED SCRIPT</span>
					<span class="word-count">{project.transcript.length} WORDS</span>
				</div>
				<div class="interactive-word-list">
					{#each project.transcript as w}
						{@const isSelected = currentTime >= w.start && currentTime <= w.end}
						<button
							type="button"
							class="inspector-word-pill"
							class:active={isSelected}
							class:strong={w.emphasis}
							onclick={() => (currentTime = w.start)}
						>
							<span class="w-val">{w.word}</span>
							<span class="w-time">{w.start.toFixed(1)}s</span>
						</button>
					{/each}
				</div>
			</div>
		</aside>
	</div>

	<!-- Export Dialog Modal -->
	{#if exportModalOpen}
		<div class="modal-backdrop" role="dialog" aria-modal="true">
			<div class="modal-box">
				<div class="modal-header">
					<span class="mono-tag">// DISPATCHING CLOUD NVENC RENDER</span>
				</div>
				<div class="modal-body">
					<h3 class="modal-title">
						{#if exportProgress < 100}
							RENDERING VERTICAL SHORT...
						{:else}
							EXPORT COMPLETE // READY FOR PUBLISHING
						{/if}
					</h3>
					<div class="progress-track">
						<div class="progress-fill" style="width: {exportProgress}%"></div>
					</div>
					<div class="progress-metrics">
						<span>PROFILE: {selectedAspect} HEVC 60FPS</span>
						<span class="lime-text">{exportProgress}%</span>
					</div>
				</div>
				<div class="modal-footer">
					{#if exportProgress >= 100}
						<button
							type="button"
							class="btn-primary"
							onclick={() => (exportModalOpen = false)}
						>
							<span>Download Video Master (.mp4)</span>
						</button>
					{:else}
						<button
							type="button"
							class="btn-outline"
							onclick={() => (exportModalOpen = false)}
						>
							<span>Cancel</span>
						</button>
					{/if}
				</div>
			</div>
		</div>
	{/if}
</div>

<style>
	.editor-shell {
		width: 100vw;
		height: 100vh;
		background: #050508;
		display: flex;
		flex-direction: column;
		overflow: hidden;
	}

	/* Topbar */
	.editor-topbar {
		height: 54px;
		background: #0b0b10;
		border-bottom: 1px solid var(--border-medium);
		padding: 0 1.25rem;
		display: flex;
		align-items: center;
		justify-content: space-between;
		z-index: 10;
	}

	.topbar-left {
		display: flex;
		align-items: center;
		gap: 1.25rem;
	}

	.back-link {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		color: var(--text-secondary);
		text-decoration: none;
		font-family: var(--font-mono);
		font-size: 0.75rem;
		padding: 4px 8px;
		background: #14141d;
		border: 1px solid var(--border-subtle);
		border-radius: var(--radius-xs);
		transition: all 0.15s ease;
	}

	.back-link:hover {
		color: var(--color-lime);
		border-color: var(--color-lime);
	}

	.project-indicator {
		display: flex;
		align-items: center;
		gap: 0.5rem;
	}

	.file-name {
		font-family: var(--font-sans);
		font-size: 0.8125rem;
		font-weight: 600;
		color: var(--text-primary);
		max-width: 260px;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.badge-fps, .badge-raw {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		background: rgba(255, 255, 255, 0.05);
		color: var(--text-muted);
		padding: 2px 5px;
		border-radius: var(--radius-xs);
	}

	.badge-raw {
		color: var(--color-lime);
		border: 1px solid var(--color-lime-border);
		background: var(--color-lime-dim);
	}

	.timecode-box {
		font-family: var(--font-mono);
		font-size: 1rem;
		font-weight: 700;
		background: #050508;
		border: 1px solid var(--border-subtle);
		padding: 4px 12px;
		border-radius: var(--radius-xs);
		display: flex;
		align-items: baseline;
		gap: 2px;
	}

	.tc-active {
		color: var(--color-lime);
	}

	.tc-sep, .tc-frames {
		color: var(--text-dim);
	}

	.topbar-right {
		display: flex;
		align-items: center;
		gap: 1rem;
	}

	.cluster-status {
		display: flex;
		align-items: center;
		gap: 0.4rem;
		font-family: var(--font-mono);
		font-size: 0.625rem;
		color: var(--text-secondary);
	}

	.pulse-dot {
		width: 6px;
		height: 6px;
		border-radius: 50%;
		background: var(--color-lime);
		box-shadow: 0 0 6px var(--color-lime);
	}

	.export-action-btn {
		font-size: 0.875rem;
		padding: 0.45rem 1rem;
	}

	/* Main Workspace 3-pane layout */
	.editor-surface {
		flex: 1;
		display: grid;
		grid-template-columns: 280px 1fr 300px;
		overflow: hidden;
	}

	@media (max-width: 1080px) {
		.editor-surface {
			grid-template-columns: 240px 1fr;
		}
		.editor-inspector {
			display: none;
		}
	}

	@media (max-width: 768px) {
		.editor-surface {
			grid-template-columns: 1fr;
		}
		.editor-sidebar {
			display: none;
		}
	}

	/* Left Sidebar */
	.editor-sidebar {
		background: #08080c;
		border-right: 1px solid var(--border-subtle);
		display: flex;
		flex-direction: column;
		gap: 1rem;
		padding: 1rem;
		overflow-y: auto;
	}

	.sidebar-header {
		padding-bottom: 0.5rem;
		border-bottom: 1px solid var(--border-subtle);
	}

	.sources-list {
		display: flex;
		flex-direction: column;
		gap: 0.65rem;
	}

	.source-card {
		background: #0f0f16;
		border: 1px solid var(--border-subtle);
		padding: 0.75rem;
		border-radius: var(--radius-xs);
		text-align: left;
		cursor: pointer;
		display: flex;
		flex-direction: column;
		gap: 0.35rem;
		transition: all 0.15s ease;
	}

	.source-card:hover {
		border-color: var(--border-medium);
	}

	.source-card.active {
		border-color: var(--color-lime);
		background: rgba(212, 255, 0, 0.04);
	}

	.card-top {
		display: flex;
		justify-content: space-between;
		font-family: var(--font-mono);
		font-size: 0.5625rem;
	}

	.source-channel {
		color: var(--text-dim);
	}

	.source-dur {
		color: var(--text-secondary);
	}

	.source-title {
		font-family: var(--font-sans);
		font-size: 0.75rem;
		font-weight: 600;
		color: var(--text-primary);
		line-height: 1.3;
	}

	.source-hook-score {
		display: flex;
		align-items: center;
		gap: 0.3rem;
		font-family: var(--font-mono);
		font-size: 0.625rem;
		color: var(--color-lime);
		font-weight: 700;
	}

	:global(.flame-icon) {
		color: var(--color-lime);
	}

	.file-dropzone {
		border: 1px dashed var(--border-medium);
		border-radius: var(--radius-xs);
		padding: 1.5rem 1rem;
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		gap: 0.4rem;
		background: rgba(255, 255, 255, 0.01);
		cursor: pointer;
		text-align: center;
	}

	:global(.drop-icon) {
		color: var(--color-lime);
	}

	.drop-text {
		font-family: var(--font-mono);
		font-size: 0.6875rem;
		color: var(--text-primary);
		font-weight: 600;
	}

	.drop-hint {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		color: var(--text-dim);
	}

	.sidebar-footer {
		margin-top: auto;
		padding-top: 0.75rem;
		border-top: 1px solid var(--border-subtle);
	}

	/* Center Stage */
	.editor-stage {
		display: flex;
		flex-direction: column;
		background: #040406;
		overflow: hidden;
	}

	.stage-toolbar {
		height: 44px;
		background: #09090e;
		border-bottom: 1px solid var(--border-subtle);
		padding: 0 1rem;
		display: flex;
		justify-content: space-between;
		align-items: center;
	}

	.toolbar-left {
		display: flex;
		align-items: center;
		gap: 0.65rem;
	}

	.mono-label {
		font-family: var(--font-mono);
		font-size: 0.625rem;
		color: var(--text-dim);
	}

	.aspect-group {
		display: flex;
		gap: 0.25rem;
	}

	.asp-btn {
		background: #12121a;
		border: 1px solid var(--border-subtle);
		color: var(--text-secondary);
		font-family: var(--font-mono);
		font-size: 0.625rem;
		padding: 3px 7px;
		border-radius: var(--radius-xs);
		cursor: pointer;
	}

	.asp-btn.active {
		border-color: var(--color-lime);
		background: var(--color-lime-dim);
		color: var(--color-lime);
		font-weight: 700;
	}

	.toolbar-right {
		display: flex;
		gap: 0.4rem;
	}

	.tool-toggle {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		background: #111118;
		border: 1px solid var(--border-subtle);
		color: var(--text-muted);
		padding: 3px 6px;
		border-radius: var(--radius-xs);
		cursor: pointer;
	}

	.tool-toggle.active {
		border-color: var(--color-lime);
		color: var(--color-lime);
		background: var(--color-lime-dim);
	}

	.stage-viewport-area {
		flex: 1;
		display: flex;
		align-items: center;
		justify-content: center;
		padding: 1.5rem;
		position: relative;
		overflow: hidden;
	}

	.canvas-box {
		transition: all 0.25s cubic-bezier(0.2, 0, 0, 1);
		border: 2px solid #232330;
		border-radius: 8px;
		overflow: hidden;
		box-shadow: 0 20px 50px rgba(0, 0, 0, 0.9);
	}

	.frame-916 {
		width: 240px;
		height: 426px;
	}

	.frame-11 {
		width: 320px;
		height: 320px;
	}

	.frame-169 {
		width: 480px;
		height: 270px;
		max-width: 90%;
	}

	.frame-45 {
		width: 280px;
		height: 350px;
	}

	.canvas-screen {
		width: 100%;
		height: 100%;
		background: radial-gradient(circle at 50% 30%, #1c1c28 0%, #060609 85%);
		position: relative;
		display: flex;
		align-items: center;
		justify-content: center;
	}

	.canvas-grid-bg {
		position: absolute;
		inset: 0;
		background-image: 
			linear-gradient(rgba(255, 255, 255, 0.02) 1px, transparent 1px),
			linear-gradient(90deg, rgba(255, 255, 255, 0.02) 1px, transparent 1px);
		background-size: 20px 20px;
	}

	.viewport-speaker-stage {
		position: relative;
		z-index: 2;
		display: flex;
		flex-direction: column;
		align-items: center;
	}

	.cv-target-box {
		position: absolute;
		inset: -14px;
		border: 1px dashed rgba(212, 255, 0, 0.4);
		pointer-events: none;
	}

	.cross-corner {
		position: absolute;
		width: 8px;
		height: 8px;
		border-color: var(--color-lime);
		border-style: solid;
	}
	.cross-corner.tl { top: -2px; left: -2px; border-width: 2px 0 0 2px; }
	.cross-corner.tr { top: -2px; right: -2px; border-width: 2px 2px 0 0; }
	.cross-corner.bl { bottom: -2px; left: -2px; border-width: 0 0 2px 2px; }
	.cross-corner.br { bottom: -2px; right: -2px; border-width: 0 2px 2px 0; }

	.cv-id-badge {
		position: absolute;
		top: -18px;
		left: 0;
		font-family: var(--font-mono);
		font-size: 0.45rem;
		background: var(--color-lime);
		color: #000;
		padding: 1px 3px;
		font-weight: 700;
	}

	.speaker-geom {
		display: flex;
		flex-direction: column;
		align-items: center;
	}

	.geom-head {
		width: 52px;
		height: 60px;
		background: #2b2b3a;
		border-radius: 26px;
		border: 1px solid rgba(255, 255, 255, 0.1);
	}

	.geom-torso {
		width: 96px;
		height: 70px;
		background: #1b1b26;
		border-radius: 30px 30px 0 0;
		margin-top: -6px;
	}

	.safe-zones-overlay {
		position: absolute;
		inset: 0;
		pointer-events: none;
		z-index: 4;
	}

	.top-safe {
		position: absolute;
		top: 6px;
		left: 6px;
		right: 6px;
		border-bottom: 1px dashed rgba(255, 60, 60, 0.4);
		font-family: var(--font-mono);
		font-size: 0.45rem;
		color: rgba(255, 100, 100, 0.8);
		padding: 2px;
	}

	.bottom-safe {
		position: absolute;
		bottom: 30px;
		left: 10px;
		right: 10px;
		border-top: 1px dashed rgba(212, 255, 0, 0.4);
		font-family: var(--font-mono);
		font-size: 0.45rem;
		color: var(--color-lime);
		text-align: center;
		padding-top: 2px;
	}

	.right-safe {
		position: absolute;
		right: 4px;
		top: 50px;
		bottom: 60px;
		width: 20px;
		border-left: 1px dashed rgba(255, 60, 60, 0.3);
		font-family: var(--font-mono);
		font-size: 0.4rem;
		color: rgba(255, 100, 100, 0.6);
		writing-mode: vertical-rl;
		padding-left: 2px;
	}

	.kinetic-caption-canvas {
		position: absolute;
		bottom: 45px;
		left: 0;
		right: 0;
		z-index: 8;
		text-align: center;
		padding: 0 1rem;
	}

	.active-word-display {
		font-size: 1.45rem;
		font-weight: 800;
		text-transform: uppercase;
		display: inline-block;
	}

	.font-hype .active-word-display {
		font-family: var(--font-display);
		color: var(--color-lime);
		text-shadow: 0 0 16px var(--color-lime-glow);
	}

	.font-editorial .active-word-display {
		font-family: Georgia, serif;
		font-style: italic;
		color: #ffffff;
		text-transform: none;
	}

	.font-mono .active-word-display {
		font-family: var(--font-mono);
		color: #00F0FF;
	}

	.font-box .active-word-display {
		font-family: var(--font-sans);
		background: rgba(0,0,0,0.85);
		color: #fff;
		padding: 2px 8px;
	}

	/* Timeline Strip */
	.stage-timeline {
		background: #09090e;
		border-top: 1px solid var(--border-medium);
		padding: 0.75rem 1rem;
		display: flex;
		flex-direction: column;
		gap: 0.65rem;
	}

	.transport-controls {
		display: flex;
		align-items: center;
		gap: 0.5rem;
	}

	.btn-icon {
		width: 28px;
		height: 28px;
		background: #14141c;
		border: 1px solid var(--border-subtle);
		color: var(--text-secondary);
		border-radius: var(--radius-xs);
		display: flex;
		align-items: center;
		justify-content: center;
		cursor: pointer;
	}

	.btn-play-pause {
		width: 32px;
		height: 32px;
		background: #1a1a24;
		border: 1px solid var(--color-lime-border);
		color: var(--color-lime);
		border-radius: var(--radius-xs);
		display: flex;
		align-items: center;
		justify-content: center;
		cursor: pointer;
	}

	.timeline-tc-readout {
		font-family: var(--font-mono);
		font-size: 0.75rem;
		display: flex;
		gap: 0.25rem;
		margin-left: 0.5rem;
	}

	.timeline-tc-readout .active-val {
		color: var(--text-primary);
		font-weight: 600;
	}

	.timeline-tc-readout .sep, .timeline-tc-readout .total-val {
		color: var(--text-dim);
	}

	.transport-stats {
		margin-left: auto;
		display: flex;
		gap: 0.5rem;
	}

	.stat-tag {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		color: var(--text-muted);
		background: rgba(255, 255, 255, 0.04);
		padding: 2px 6px;
		border-radius: var(--radius-xs);
	}

	.stat-tag.lime {
		color: var(--color-lime);
		background: var(--color-lime-dim);
		border: 1px solid var(--color-lime-border);
	}

	/* Right Inspector */
	.editor-inspector {
		background: #08080c;
		border-left: 1px solid var(--border-subtle);
		display: flex;
		flex-direction: column;
		gap: 1.25rem;
		padding: 1rem;
		overflow-y: auto;
	}

	.section-title-bar {
		display: flex;
		justify-content: space-between;
		align-items: center;
		padding-bottom: 0.5rem;
		border-bottom: 1px solid var(--border-subtle);
		margin-bottom: 0.75rem;
	}

	.word-count {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		color: var(--text-dim);
	}

	.presets-stack {
		display: flex;
		flex-direction: column;
		gap: 0.5rem;
	}

	.preset-selector {
		background: #0f0f16;
		border: 1px solid var(--border-subtle);
		padding: 0.65rem;
		border-radius: var(--radius-xs);
		display: flex;
		justify-content: space-between;
		align-items: center;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.preset-selector:hover {
		border-color: var(--border-medium);
	}

	.preset-selector.active {
		border-color: var(--color-lime);
		background: rgba(212, 255, 0, 0.04);
	}

	.p-name {
		font-family: var(--font-mono);
		font-size: 0.625rem;
		color: var(--text-secondary);
	}

	.preset-selector.active .p-name {
		color: var(--color-lime);
	}

	.p-preview {
		font-size: 0.8125rem;
		font-weight: 700;
	}

	.interactive-word-list {
		display: flex;
		flex-wrap: wrap;
		gap: 0.35rem;
		max-height: 380px;
		overflow-y: auto;
	}

	.inspector-word-pill {
		background: #11111a;
		border: 1px solid var(--border-subtle);
		padding: 3px 6px;
		border-radius: var(--radius-xs);
		display: flex;
		gap: 0.25rem;
		align-items: baseline;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.inspector-word-pill.active {
		border-color: var(--color-lime);
		background: var(--color-lime);
		color: #000;
	}

	.inspector-word-pill.active .w-time {
		color: #333;
	}

	.inspector-word-pill.strong .w-val {
		font-weight: 700;
	}

	.w-val {
		font-family: var(--font-sans);
		font-size: 0.75rem;
	}

	.w-time {
		font-family: var(--font-mono);
		font-size: 0.5rem;
		color: var(--text-dim);
	}

	/* Modal Backdrop */
	.modal-backdrop {
		position: fixed;
		inset: 0;
		background: rgba(0, 0, 0, 0.85);
		backdrop-filter: blur(8px);
		display: flex;
		align-items: center;
		justify-content: center;
		z-index: 2000;
		padding: 1.5rem;
	}

	.modal-box {
		background: #0e0e16;
		border: 1px solid var(--border-medium);
		border-radius: var(--radius-xs);
		width: 100%;
		max-width: 480px;
		padding: 2rem;
		display: flex;
		flex-direction: column;
		gap: 1.5rem;
		box-shadow: 0 20px 60px rgba(0,0,0,0.9);
	}

	.modal-header {
		padding-bottom: 0.75rem;
		border-bottom: 1px solid var(--border-subtle);
	}

	.modal-title {
		font-family: var(--font-display);
		font-size: 1.5rem;
		font-weight: 800;
		color: var(--text-primary);
		text-transform: uppercase;
		margin-bottom: 1rem;
	}

	.progress-track {
		height: 6px;
		background: #1c1c28;
		border-radius: 3px;
		overflow: hidden;
		margin-bottom: 0.5rem;
	}

	.progress-fill {
		height: 100%;
		background: var(--color-lime);
		box-shadow: 0 0 10px var(--color-lime);
		transition: width 0.15s ease;
	}

	.progress-metrics {
		display: flex;
		justify-content: space-between;
		font-family: var(--font-mono);
		font-size: 0.6875rem;
		color: var(--text-muted);
	}

	.modal-footer {
		display: flex;
		justify-content: flex-end;
		gap: 0.75rem;
		padding-top: 1rem;
		border-top: 1px solid var(--border-subtle);
	}
</style>
