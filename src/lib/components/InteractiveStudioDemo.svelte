<script lang="ts">
	import { DEMO_PROJECTS, ASPECT_RATIOS, CAPTION_STYLES, type DemoProject } from '$lib/data/demoData';
	import WaveformVisualizer from './WaveformVisualizer.svelte';
	import { 
		Play, Pause, SkipBack, SkipForward, Volume2, Maximize, 
		Sliders, Layers, Sparkles, Check, Download, Video, ShieldCheck, Flame, ArrowUpRight
	} from 'lucide-svelte';

	// Active State
	let selectedProjectIndex = $state(0);
	let currentProject: DemoProject = $derived(DEMO_PROJECTS[selectedProjectIndex]);

	let isPlaying = $state(false);
	let currentTime = $state(1.4); // seconds into clip
	let selectedAspect = $state('9:16');
	let selectedCaptionStyle = $state('hype');
	let showSafeZones = $state(true);
	let showTrackingBoxes = $state(true);

	// Playback interval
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

	// Find active word based on currentTime
	let activeWord = $derived(
		currentProject.transcript.find(w => currentTime >= w.start && currentTime <= w.end) || currentProject.transcript[0]
	);

	let activeProgressPercent = $derived((currentTime / 7.5) * 100);

	function handleWordClick(wordObj: { start: number }) {
		currentTime = wordObj.start;
	}

	function togglePlay() {
		isPlaying = !isPlaying;
	}
</script>

<section id="demo" class="studio-demo-section" aria-labelledby="demo-heading">
	<div class="demo-container">
		<!-- Section Header -->
		<div class="section-meta-bar">
			<div class="meta-left">
				<span class="pillar-marker">REAL INTERFACE CONTROLS</span>
				<h2 id="demo-heading" class="section-title">THE CUTFLOW STUDIO ENGINE</h2>
			</div>
			<div class="meta-right">
				<span class="live-status-pill">
					<span class="live-dot"></span>
					<span>LIVE INTERACTIVE INSTANCE // TEST WITH REAL FOOTAGE</span>
				</span>
			</div>
		</div>

		<!-- Studio Interface Rack -->
		<div class="studio-rack">
			<!-- Top Control Bar: Source Video Selectors -->
			<div class="rack-header">
				<div class="rack-title-zone">
					<span class="mono-label">SOURCE FOOTAGE:</span>
					<div class="project-pill-selector" role="tablist">
						{#each DEMO_PROJECTS as project, idx}
							<button
								type="button"
								class="project-tab"
								class:active={selectedProjectIndex === idx}
								onclick={() => {
									selectedProjectIndex = idx;
									currentTime = 0.1;
								}}
								role="tab"
								aria-selected={selectedProjectIndex === idx}
							>
								<span class="tab-index">0{idx + 1}</span>
								<span class="tab-name">{project.title.split('—')[0]}</span>
							</button>
						{/each}
					</div>
				</div>

				<div class="rack-telemetry-zone">
					<span class="telemetry-badge">{currentProject.sourceResolution}</span>
					<span class="telemetry-badge accent">VIRAL HOOK: {currentProject.viralScore}%</span>
				</div>
			</div>

			<!-- Main 3-Column Studio Workspace -->
			<div class="workspace-grid">
				<!-- Left Column: Synchronized Transcript & Hook Inspector -->
				<div class="studio-column transcript-column">
					<div class="column-header">
						<span class="col-title">// ACOUSTIC TRANSCRIPT SCRUBBER</span>
						<span class="sub-hint">CLICK ANY WORD TO SEEK</span>
					</div>

					<div class="hook-banner">
						<div class="hook-banner-top">
							<Flame size={14} class="flame-icon" />
							<span class="hook-label">AI DETECTED HOOK</span>
							<span class="hook-tc">{currentProject.highlightTimecode}</span>
						</div>
						<p class="hook-text">{currentProject.hookSummary}</p>
					</div>

					<!-- Interactive Word Scrubber Box -->
					<div class="transcript-words-scroll">
						{#each currentProject.transcript as wordItem}
							{@const isWordActive = currentTime >= wordItem.start && currentTime <= wordItem.end}
							<button
								type="button"
								class="transcript-word-chip"
								class:active={isWordActive}
								class:emphasis={wordItem.emphasis}
								onclick={() => handleWordClick(wordItem)}
								aria-label={`Jump to word ${wordItem.word} at ${wordItem.start}s`}
							>
								<span class="w-text">{wordItem.word}</span>
								<span class="w-time">{wordItem.start.toFixed(1)}s</span>
							</button>
						{/each}
					</div>

					<!-- Speaker Legend -->
					<div class="speakers-panel">
						<span class="mono-label">ACTIVE DIARIZATION:</span>
						{#each currentProject.speakers as spk}
							<div class="speaker-row">
								<span class="spk-indicator" style="background: {spk.color}"></span>
								<span class="spk-name">{spk.name}</span>
								<span class="spk-role">{spk.role}</span>
							</div>
						{/each}
					</div>
				</div>

				<!-- Center Column: Live Re-Framed Video Viewport -->
				<div class="studio-column preview-column">
					<div class="column-header">
						<div class="viewport-toggles">
							<span class="col-title">// ACTIVE RE-FRAME PREVIEW</span>
							<div class="aspect-buttons" role="radiogroup" aria-label="Aspect Ratio Selector">
								{#each ASPECT_RATIOS as aspect}
									<button
										type="button"
										class="aspect-btn"
										class:active={selectedAspect === aspect.id}
										onclick={() => (selectedAspect = aspect.id)}
										role="radio"
										aria-checked={selectedAspect === aspect.id}
									>
										{aspect.id}
									</button>
								{/each}
							</div>
						</div>
					</div>

					<!-- Video Stage Container (Physically adjusts to selected aspect ratio) -->
					<div class="viewport-stage">
						<div
							class="aspect-container"
							class:aspect-916={selectedAspect === '9:16'}
							class:aspect-11={selectedAspect === '1:1'}
							class:aspect-169={selectedAspect === '16:9'}
							class:aspect-45={selectedAspect === '4:5'}
						>
							<!-- Background simulated studio video feed -->
							<div class="video-feed-bg">
								<!-- Video grid lines & lighting -->
								<div class="feed-grid"></div>

								<!-- Simulated speaker visual with dynamic camera crop center -->
								<div class="feed-speaker">
									<div class="camera-tracking-box" class:hidden={!showTrackingBoxes}>
										<div class="box-corner tl"></div>
										<div class="box-corner tr"></div>
										<div class="box-corner bl"></div>
										<div class="box-corner br"></div>
										<span class="track-label">AUTOFRAME: {currentProject.speakers[0].name}</span>
									</div>
									<div class="speaker-figure">
										<div class="figure-head"></div>
										<div class="figure-body"></div>
									</div>
								</div>

								<!-- Safe Zone UI Overlay Lines -->
								{#if showSafeZones}
									<div class="safe-zone-guides" aria-hidden="true">
										<div class="guide-top">SYSTEM STATUS SAFE (TOP 12%)</div>
										<div class="guide-bottom">CAPTION TARGET ZONE</div>
										<div class="guide-right">ICONS</div>
									</div>
								{/if}

								<!-- Rendered Kinetic Caption Layer -->
								<div class="live-caption-overlay" class:style-hype={selectedCaptionStyle === 'hype'} class:style-editorial={selectedCaptionStyle === 'editorial'} class:style-mono={selectedCaptionStyle === 'mono'} class:style-box={selectedCaptionStyle === 'box'}>
									<div class="active-caption-bubble">
										<span class="caption-display-text">{activeWord?.word || ''}</span>
									</div>
								</div>

								<!-- Audio meter floating on canvas -->
								<div class="canvas-audio-meter">
									<div class="db-bar" style="height: {Math.min(100, (currentProject.waveform[Math.floor(currentTime * 4) % currentProject.waveform.length] || 50))}%"></div>
								</div>
							</div>
						</div>
					</div>

					<!-- Playback Controls Bar -->
					<div class="preview-controls-bar">
						<div class="left-controls">
							<button
								type="button"
								class="ctrl-btn"
								onclick={() => (currentTime = Math.max(0.1, currentTime - 1.5))}
								aria-label="Seek back 1.5 seconds"
							>
								<SkipBack size={15} />
							</button>

							<button
								type="button"
								class="play-main-btn"
								onclick={togglePlay}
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
								class="ctrl-btn"
								onclick={() => (currentTime = Math.min(7.4, currentTime + 1.5))}
								aria-label="Seek forward 1.5 seconds"
							>
								<SkipForward size={15} />
							</button>

							<div class="time-readout">
								<span class="current">00:0{Math.floor(currentTime)}:{(currentTime % 1 * 60).toFixed(0).padStart(2, '0')}</span>
								<span class="separator">/</span>
								<span class="total">00:07:30</span>
							</div>
						</div>

						<div class="right-toggles">
							<button
								type="button"
								class="toggle-chip"
								class:active={showSafeZones}
								onclick={() => (showSafeZones = !showSafeZones)}
							>
								SAFE ZONES
							</button>
							<button
								type="button"
								class="toggle-chip"
								class:active={showTrackingBoxes}
								onclick={() => (showTrackingBoxes = !showTrackingBoxes)}
							>
								CV TRACK
							</button>
						</div>
					</div>

					<!-- Waveform scrub bar -->
					<div class="preview-waveform-bar">
						<WaveformVisualizer
							waveform={currentProject.waveform}
							isPlaying={isPlaying}
							activePercent={activeProgressPercent}
							height={38}
							onseek={(pct) => (currentTime = (pct / 100) * 7.5)}
						/>
					</div>
				</div>

				<!-- Right Column: Kinetic Typography & Mastering Controls -->
				<div class="studio-column config-column">
					<div class="column-header">
						<span class="col-title">// TYPOGRAPHY PRESETS</span>
						<span class="sub-hint">GPU VECTOR RENDER</span>
					</div>

					<div class="caption-presets-list">
						{#each CAPTION_STYLES as style}
							<button
								type="button"
								class="preset-card"
								class:active={selectedCaptionStyle === style.id}
								onclick={() => (selectedCaptionStyle = style.id)}
							>
								<div class="preset-top">
									<span class="preset-name">{style.label}</span>
									{#if selectedCaptionStyle === style.id}
										<Check size={14} class="check-icon" />
									{/if}
								</div>
								<div class="preset-preview" style="font-family: {style.font}; color: {style.color};">
									GROWING CRYSTALS
								</div>
							</button>
						{/each}
					</div>

					<!-- Export & Master Section -->
					<div class="export-box">
						<div class="export-header">
							<span class="mono-label">READY TO RENDER:</span>
							<span class="export-format">H.265 // 4K 60FPS</span>
						</div>
						<div class="export-summary">
							<div class="summary-line">
								<span>Target Aspect:</span>
								<strong>{selectedAspect} Vertical</strong>
							</div>
							<div class="summary-line">
								<span>Caption Engine:</span>
								<strong>{selectedCaptionStyle.toUpperCase()}</strong>
							</div>
							<div class="summary-line">
								<span>Estimated Render:</span>
								<strong class="lime-text">1.8 seconds (NVENC)</strong>
							</div>
						</div>

						<a href="/editor" class="btn-primary export-btn">
							<Download size={16} />
							<span>Export Clip in Editor</span>
							<ArrowUpRight size={16} />
						</a>
					</div>
				</div>
			</div>
		</div>
	</div>
</section>

<style>
	.studio-demo-section {
		padding: 6rem 1.5rem;
		background: #050508;
		border-bottom: 1px solid var(--border-subtle);
		position: relative;
	}

	.demo-container {
		max-width: 1380px;
		margin: 0 auto;
	}

	/* Meta Bar */
	.section-meta-bar {
		display: flex;
		justify-content: space-between;
		align-items: flex-end;
		padding-bottom: 1.5rem;
		border-bottom: 1px solid var(--border-subtle);
		margin-bottom: 2.5rem;
		flex-wrap: wrap;
		gap: 1rem;
	}

	.pillar-marker {
		font-family: var(--font-mono);
		font-size: 0.6875rem;
		color: var(--color-lime);
		letter-spacing: 0.1em;
		display: block;
		margin-bottom: 0.4rem;
	}

	.section-title {
		font-family: var(--font-display);
		font-size: clamp(2.2rem, 4.5vw, 3.5rem);
		font-weight: 800;
		letter-spacing: 0.02em;
		color: var(--text-primary);
		text-transform: uppercase;
		line-height: 1;
	}

	.live-status-pill {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		font-family: var(--font-mono);
		font-size: 0.6875rem;
		color: var(--text-secondary);
		background: rgba(255, 255, 255, 0.03);
		border: 1px solid var(--border-subtle);
		padding: 4px 10px;
		border-radius: var(--radius-xs);
	}

	.live-dot {
		width: 6px;
		height: 6px;
		border-radius: 50%;
		background: var(--color-lime);
		box-shadow: 0 0 8px var(--color-lime);
	}

	/* Studio Rack Wrapper */
	.studio-rack {
		background: #09090e;
		border: 1px solid var(--border-medium);
		border-radius: var(--radius-sm);
		overflow: hidden;
		box-shadow: 0 30px 80px rgba(0, 0, 0, 0.7);
	}

	/* Rack Top Header */
	.rack-header {
		display: flex;
		justify-content: space-between;
		align-items: center;
		padding: 0.85rem 1.25rem;
		background: #0f0f16;
		border-bottom: 1px solid var(--border-subtle);
		flex-wrap: wrap;
		gap: 1rem;
	}

	.rack-title-zone {
		display: flex;
		align-items: center;
		gap: 1rem;
		flex-wrap: wrap;
	}

	.mono-label {
		font-family: var(--font-mono);
		font-size: 0.6875rem;
		color: var(--text-muted);
	}

	.project-pill-selector {
		display: flex;
		gap: 0.4rem;
	}

	.project-tab {
		background: #151520;
		border: 1px solid var(--border-subtle);
		color: var(--text-secondary);
		font-family: var(--font-mono);
		font-size: 0.75rem;
		padding: 4px 10px;
		border-radius: var(--radius-xs);
		cursor: pointer;
		display: flex;
		align-items: center;
		gap: 0.4rem;
		transition: all 0.15s ease;
	}

	.project-tab:hover {
		border-color: var(--border-medium);
		color: var(--text-primary);
	}

	.project-tab.active {
		border-color: var(--color-lime);
		background: var(--color-lime-dim);
		color: var(--color-lime);
		font-weight: 600;
	}

	.tab-index {
		opacity: 0.6;
	}

	.rack-telemetry-zone {
		display: flex;
		gap: 0.65rem;
	}

	.telemetry-badge {
		font-family: var(--font-mono);
		font-size: 0.625rem;
		background: rgba(255, 255, 255, 0.04);
		color: var(--text-secondary);
		padding: 3px 8px;
		border-radius: var(--radius-xs);
		border: 1px solid var(--border-subtle);
	}

	.telemetry-badge.accent {
		background: var(--color-lime-dim);
		color: var(--color-lime);
		border-color: var(--color-lime-border);
		font-weight: 700;
	}

	/* 3-Column Workspace Grid */
	.workspace-grid {
		display: grid;
		grid-template-columns: 340px 1fr 300px;
		min-height: 580px;
	}

	@media (max-width: 1180px) {
		.workspace-grid {
			grid-template-columns: 1fr;
		}
	}

	.studio-column {
		padding: 1.25rem;
		border-right: 1px solid var(--border-subtle);
		display: flex;
		flex-direction: column;
		gap: 1.25rem;
		background: #09090e;
	}

	.studio-column:last-child {
		border-right: none;
	}

	.column-header {
		display: flex;
		justify-content: space-between;
		align-items: center;
		padding-bottom: 0.65rem;
		border-bottom: 1px solid var(--border-subtle);
	}

	.col-title {
		font-family: var(--font-mono);
		font-size: 0.6875rem;
		color: var(--text-primary);
		letter-spacing: 0.06em;
	}

	.sub-hint {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		color: var(--text-dim);
	}

	/* Left Column: Transcript Scrubber */
	.hook-banner {
		background: rgba(212, 255, 0, 0.03);
		border: 1px solid var(--color-lime-border);
		padding: 0.85rem;
		border-radius: var(--radius-xs);
	}

	.hook-banner-top {
		display: flex;
		align-items: center;
		gap: 0.4rem;
		margin-bottom: 0.35rem;
	}

	:global(.flame-icon) {
		color: var(--color-lime);
	}

	.hook-label {
		font-family: var(--font-mono);
		font-size: 0.625rem;
		font-weight: 700;
		color: var(--color-lime);
	}

	.hook-tc {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		color: var(--text-muted);
		margin-left: auto;
	}

	.hook-text {
		font-size: 0.75rem;
		color: var(--text-secondary);
		line-height: 1.4;
	}

	.transcript-words-scroll {
		flex: 1;
		display: flex;
		flex-wrap: wrap;
		gap: 0.4rem;
		padding: 0.85rem;
		background: #050508;
		border: 1px solid var(--border-subtle);
		border-radius: var(--radius-xs);
		max-height: 240px;
		overflow-y: auto;
		align-content: flex-start;
	}

	.transcript-word-chip {
		background: #101018;
		border: 1px solid var(--border-subtle);
		color: var(--text-secondary);
		padding: 4px 7px;
		border-radius: var(--radius-xs);
		cursor: pointer;
		display: flex;
		align-items: baseline;
		gap: 0.3rem;
		transition: all 0.15s ease;
	}

	.transcript-word-chip:hover {
		border-color: var(--text-secondary);
		color: var(--text-primary);
	}

	.transcript-word-chip.active {
		border-color: var(--color-lime);
		background: var(--color-lime);
		color: var(--color-lime-text);
		transform: scale(1.05);
		box-shadow: 0 0 10px var(--color-lime-glow);
	}

	.transcript-word-chip.active .w-time {
		color: rgba(0, 0, 0, 0.7);
	}

	.w-text {
		font-family: var(--font-sans);
		font-size: 0.8125rem;
		font-weight: 600;
	}

	.w-time {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		color: var(--text-dim);
	}

	.speakers-panel {
		border-top: 1px solid var(--border-subtle);
		padding-top: 0.75rem;
		display: flex;
		flex-direction: column;
		gap: 0.4rem;
	}

	.speaker-row {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		font-family: var(--font-mono);
		font-size: 0.6875rem;
	}

	.spk-indicator {
		width: 8px;
		height: 8px;
		border-radius: 50%;
	}

	.spk-name {
		color: var(--text-primary);
		font-weight: 600;
	}

	.spk-role {
		color: var(--text-muted);
		font-size: 0.625rem;
		margin-left: auto;
	}

	/* Center Column: Viewport & Canvas */
	.preview-column {
		background: #030305;
		padding: 1.25rem;
	}

	.viewport-toggles {
		display: flex;
		justify-content: space-between;
		align-items: center;
		width: 100%;
		flex-wrap: wrap;
		gap: 0.5rem;
	}

	.aspect-buttons {
		display: flex;
		gap: 0.35rem;
	}

	.aspect-btn {
		background: #14141c;
		border: 1px solid var(--border-subtle);
		color: var(--text-secondary);
		font-family: var(--font-mono);
		font-size: 0.6875rem;
		padding: 3px 8px;
		border-radius: var(--radius-xs);
		cursor: pointer;
	}

	.aspect-btn.active {
		border-color: var(--color-lime);
		background: var(--color-lime-dim);
		color: var(--color-lime);
		font-weight: 700;
	}

	.viewport-stage {
		flex: 1;
		min-height: 380px;
		display: flex;
		align-items: center;
		justify-content: center;
		position: relative;
		overflow: hidden;
		background: #060609;
		border: 1px solid var(--border-subtle);
		border-radius: var(--radius-xs);
		padding: 1rem;
	}

	.aspect-container {
		position: relative;
		transition: all 0.3s cubic-bezier(0.2, 0, 0, 1);
		border: 1.5px solid #2a2a36;
		border-radius: 6px;
		overflow: hidden;
		box-shadow: 0 16px 40px rgba(0,0,0,0.8);
	}

	.aspect-916 {
		width: 220px;
		height: 391px;
	}

	.aspect-11 {
		width: 290px;
		height: 290px;
	}

	.aspect-169 {
		width: 440px;
		height: 248px;
		max-width: 100%;
	}

	.aspect-45 {
		width: 260px;
		height: 325px;
	}

	.video-feed-bg {
		width: 100%;
		height: 100%;
		background: radial-gradient(circle at 50% 30%, #1c1c28 0%, #08080d 80%);
		position: relative;
		display: flex;
		align-items: center;
		justify-content: center;
	}

	.feed-grid {
		position: absolute;
		inset: 0;
		background-image: 
			linear-gradient(rgba(255, 255, 255, 0.03) 1px, transparent 1px),
			linear-gradient(90deg, rgba(255, 255, 255, 0.03) 1px, transparent 1px);
		background-size: 24px 24px;
	}

	.feed-speaker {
		position: relative;
		z-index: 2;
		display: flex;
		flex-direction: column;
		align-items: center;
	}

	.camera-tracking-box {
		position: absolute;
		inset: -14px;
		border: 1px dashed rgba(212, 255, 0, 0.5);
		pointer-events: none;
	}

	.camera-tracking-box.hidden {
		display: none;
	}

	.box-corner {
		position: absolute;
		width: 8px;
		height: 8px;
		border-color: var(--color-lime);
		border-style: solid;
	}
	.box-corner.tl { top: -2px; left: -2px; border-width: 2px 0 0 2px; }
	.box-corner.tr { top: -2px; right: -2px; border-width: 2px 2px 0 0; }
	.box-corner.bl { bottom: -2px; left: -2px; border-width: 0 0 2px 2px; }
	.box-corner.br { bottom: -2px; right: -2px; border-width: 0 2px 2px 0; }

	.track-label {
		position: absolute;
		top: -20px;
		left: 0;
		font-family: var(--font-mono);
		font-size: 0.5rem;
		background: var(--color-lime);
		color: #000;
		padding: 1px 4px;
		font-weight: 700;
	}

	.speaker-figure {
		display: flex;
		flex-direction: column;
		align-items: center;
	}

	.figure-head {
		width: 48px;
		height: 56px;
		background: #2b2b38;
		border-radius: 24px;
		border: 1px solid rgba(255, 255, 255, 0.12);
	}

	.figure-body {
		width: 90px;
		height: 60px;
		background: #1c1c26;
		border-radius: 28px 28px 0 0;
		margin-top: -6px;
	}

	.safe-zone-guides {
		position: absolute;
		inset: 0;
		pointer-events: none;
		z-index: 5;
	}

	.guide-top {
		position: absolute;
		top: 6px;
		left: 6px;
		right: 6px;
		border-bottom: 1px dashed rgba(255, 80, 80, 0.35);
		font-family: var(--font-mono);
		font-size: 0.45rem;
		color: rgba(255, 120, 120, 0.7);
		padding-bottom: 2px;
	}

	.guide-bottom {
		position: absolute;
		bottom: 24px;
		left: 12px;
		right: 12px;
		border-top: 1px dashed rgba(212, 255, 0, 0.35);
		font-family: var(--font-mono);
		font-size: 0.45rem;
		color: var(--color-lime);
		text-align: center;
		padding-top: 2px;
	}

	.guide-right {
		position: absolute;
		right: 4px;
		bottom: 50px;
		top: 50px;
		width: 24px;
		border-left: 1px dashed rgba(255, 80, 80, 0.35);
		font-family: var(--font-mono);
		font-size: 0.4rem;
		color: rgba(255, 120, 120, 0.6);
		writing-mode: vertical-rl;
		padding-left: 2px;
	}

	.live-caption-overlay {
		position: absolute;
		bottom: 40px;
		left: 0;
		right: 0;
		z-index: 10;
		display: flex;
		justify-content: center;
		padding: 0 1rem;
	}

	.active-caption-bubble {
		text-align: center;
	}

	.caption-display-text {
		display: inline-block;
		font-size: 1.4rem;
		font-weight: 800;
		text-transform: uppercase;
		transition: transform 0.1s ease;
	}

	/* Caption style variants */
	.style-hype .caption-display-text {
		font-family: var(--font-display);
		color: var(--color-lime);
		text-shadow: 0 0 20px var(--color-lime-glow-strong), 0 2px 4px #000;
		transform: scale(1.1);
	}

	.style-editorial .caption-display-text {
		font-family: Georgia, serif;
		font-style: italic;
		color: #ffffff;
		text-transform: none;
		text-shadow: 0 2px 6px #000;
	}

	.style-mono .caption-display-text {
		font-family: var(--font-mono);
		color: #00F0FF;
		letter-spacing: 0.08em;
		text-shadow: 0 0 10px rgba(0, 240, 255, 0.5);
	}

	.style-box .caption-display-text {
		font-family: var(--font-sans);
		background: rgba(0, 0, 0, 0.85);
		color: #ffffff;
		padding: 2px 8px;
		border-radius: 2px;
		font-size: 1.1rem;
	}

	.canvas-audio-meter {
		position: absolute;
		left: 8px;
		bottom: 12px;
		width: 4px;
		height: 36px;
		background: rgba(255, 255, 255, 0.1);
		display: flex;
		align-items: flex-end;
	}

	.db-bar {
		width: 100%;
		background: var(--color-lime);
	}

	/* Preview Controls Bar */
	.preview-controls-bar {
		display: flex;
		justify-content: space-between;
		align-items: center;
		padding: 0.65rem 0.5rem;
		background: #0b0b10;
		border: 1px solid var(--border-subtle);
		border-radius: var(--radius-xs);
		flex-wrap: wrap;
		gap: 0.5rem;
	}

	.left-controls {
		display: flex;
		align-items: center;
		gap: 0.5rem;
	}

	.ctrl-btn {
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

	.ctrl-btn:hover {
		color: var(--text-primary);
		border-color: var(--border-medium);
	}

	.play-main-btn {
		width: 32px;
		height: 32px;
		background: #191924;
		border: 1px solid var(--color-lime-border);
		color: var(--color-lime);
		border-radius: var(--radius-xs);
		display: flex;
		align-items: center;
		justify-content: center;
		cursor: pointer;
		box-shadow: 0 0 10px var(--color-lime-dim);
	}

	.time-readout {
		font-family: var(--font-mono);
		font-size: 0.75rem;
		display: flex;
		gap: 0.25rem;
		margin-left: 0.5rem;
	}

	.time-readout .current {
		color: var(--text-primary);
		font-weight: 600;
	}

	.time-readout .separator, .time-readout .total {
		color: var(--text-dim);
	}

	.right-toggles {
		display: flex;
		gap: 0.35rem;
	}

	.toggle-chip {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		background: #12121a;
		border: 1px solid var(--border-subtle);
		color: var(--text-muted);
		padding: 3px 6px;
		border-radius: var(--radius-xs);
		cursor: pointer;
	}

	.toggle-chip.active {
		border-color: var(--color-lime);
		color: var(--color-lime);
		background: var(--color-lime-dim);
	}

	/* Right Column: Presets & Export */
	.config-column {
		background: #09090e;
	}

	.caption-presets-list {
		display: flex;
		flex-direction: column;
		gap: 0.65rem;
	}

	.preset-card {
		background: #101018;
		border: 1px solid var(--border-subtle);
		padding: 0.75rem;
		border-radius: var(--radius-xs);
		cursor: pointer;
		text-align: left;
		display: flex;
		flex-direction: column;
		gap: 0.35rem;
		transition: all 0.15s ease;
	}

	.preset-card:hover {
		border-color: var(--border-medium);
	}

	.preset-card.active {
		border-color: var(--color-lime);
		background: rgba(212, 255, 0, 0.03);
	}

	.preset-top {
		display: flex;
		justify-content: space-between;
		align-items: center;
	}

	.preset-name {
		font-family: var(--font-mono);
		font-size: 0.625rem;
		color: var(--text-muted);
	}

	.preset-card.active .preset-name {
		color: var(--color-lime);
	}

	:global(.check-icon) {
		color: var(--color-lime);
	}

	.preset-preview {
		font-size: 0.95rem;
		font-weight: 700;
	}

	.export-box {
		margin-top: auto;
		background: #050508;
		border: 1px solid var(--border-subtle);
		padding: 1rem;
		border-radius: var(--radius-xs);
		display: flex;
		flex-direction: column;
		gap: 0.75rem;
	}

	.export-header {
		display: flex;
		justify-content: space-between;
		font-family: var(--font-mono);
		font-size: 0.625rem;
	}

	.export-format {
		color: var(--text-secondary);
	}

	.export-summary {
		display: flex;
		flex-direction: column;
		gap: 0.35rem;
		font-size: 0.75rem;
		border-top: 1px solid var(--border-subtle);
		border-bottom: 1px solid var(--border-subtle);
		padding: 0.5rem 0;
	}

	.summary-line {
		display: flex;
		justify-content: space-between;
		color: var(--text-muted);
	}

	.summary-line strong {
		color: var(--text-primary);
	}

	.lime-text {
		color: var(--color-lime) !important;
	}

	.export-btn {
		width: 100%;
		font-size: 0.95rem;
		padding: 0.75rem;
	}
</style>
