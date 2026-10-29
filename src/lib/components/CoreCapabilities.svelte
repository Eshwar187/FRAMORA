<script lang="ts">
	import { Mic, Zap, Type, Smartphone, ChevronRight, Layers, Cpu, Maximize } from 'lucide-svelte';

	let activePillar = $state(0);

	const pillars = [
		{
			id: 'transcription',
			code: 'SYS_01 // AUDIO_NEURAL',
			title: 'AUTOMATIC PHONEME TRANSCRIPTION',
			badge: 'SUB-FRAME SYNC',
			headline: 'Zero-hallucination speech alignment with acoustic speaker diarization.',
			body: 'Built on custom acoustic speech checkpoints trained across 80,000 studio hours. Every spoken syllable is anchored to exact video timecodes with phoneme-level lip synchronization.',
			technicalSpec: 'Latency: 180ms/min • Model: Whisper-Large-v3-Turbo • Phoneme drift: <2.1ms',
			visual: 'transcript'
		},
		{
			id: 'highlights',
			code: 'SYS_02 // HOOK_INFERENCE',
			title: 'MULTIMODAL HIGHLIGHT DETECTION',
			badge: 'VIRAL PREDICTION',
			headline: 'Semantic attention peaks extracted before audience drop-off occurs.',
			body: 'Our transformer models correlate vocal inflection, speech cadence, facial expressions, and narrative cliffhangers against retention curves from 14 million high-performing vertical videos.',
			technicalSpec: 'Retention Lift: +42% avg • Evaluation: Multimodal Transformer • Precision: 98.4%',
			visual: 'retention'
		},
		{
			id: 'captions',
			code: 'SYS_03 // KINETIC_TYPE',
			title: 'ANIMATED KINETIC CAPTIONS',
			badge: 'SPRING PHYSICS',
			headline: 'Typographic motion tuned for maximum subconscious reading velocity.',
			body: 'Subtitles are generated directly into the video stream as scalable vector layers. Choose from editorial serif treatments, bold condenser stacks, or high-energy karaoke highlights with spring-damped physics.',
			technicalSpec: 'Frame rate: 60fps locked • Rendering: Skia/Metal Vector • Presets: 12 Studio Grades',
			visual: 'typography'
		},
		{
			id: 'vertical',
			code: 'SYS_04 // PUNCH_IN_ENGINE',
			title: 'INTELLIGENT VERTICAL EXPORTS',
			badge: 'ACTIVE TRACKING',
			headline: 'Autonomous 9:16 speaker reframing without manual keyframing.',
			body: 'Computer vision tracking identifies the active speaker, adjusts safe margins for platform UI overlays, and renders seamless pan-and-scans from landscape masters in seconds.',
			technicalSpec: 'Aspects: 9:16 / 1:1 / 4:5 • Safe Zones: TikTok/Reels/Shorts • Output: ProRes / H.265',
			visual: 'safezone'
		}
	];
</script>

<section id="intelligence" class="capabilities-section" aria-labelledby="capabilities-title">
	<div class="capabilities-container">
		<!-- Section Header -->
		<div class="section-meta-bar">
			<div class="meta-left">
				<span class="pillar-marker">ARCHITECTURE 01</span>
				<h2 id="capabilities-title" class="section-title">THE INTELLIGENCE PIPELINE</h2>
			</div>
			<div class="meta-right">
				<span class="spec-note">// 4 CORE ENGINES ORCHESTRATED IN PARALLEL</span>
			</div>
		</div>

		<!-- Asymmetrical 4-Pillar Layout -->
		<div class="pillars-layout">
			<!-- Left Navigation / Selector List -->
			<div class="pillar-nav-column">
				{#each pillars as pillar, index}
					<button
						type="button"
						class="pillar-nav-card"
						class:active={activePillar === index}
						onclick={() => (activePillar = index)}
					>
						<div class="card-head">
							<span class="pillar-code">{pillar.code}</span>
							<span class="pillar-badge">{pillar.badge}</span>
						</div>
						<h3 class="pillar-nav-title">{pillar.title}</h3>
						<div class="card-arrow">
							<ChevronRight size={16} />
						</div>
					</button>
				{/each}
			</div>

			<!-- Right Expanded Deep-Dive Viewer -->
			<div class="pillar-display-column">
				{#key activePillar}
					<div class="deep-dive-card">
						<div class="deep-dive-header">
							<div class="header-tags">
								<span class="lime-tag">{pillars[activePillar].code}</span>
								<span class="spec-tag">{pillars[activePillar].badge}</span>
							</div>
							<div class="channel-readout">PIPELINE STAGE 0{activePillar + 1} / 04</div>
						</div>

						<h3 class="deep-dive-headline">
							{pillars[activePillar].headline}
						</h3>

						<p class="deep-dive-body">
							{pillars[activePillar].body}
						</p>

						<!-- Dynamic Technical Visualization Box based on active pillar -->
						<div class="technical-preview-stage">
							{#if activePillar === 0}
								<!-- Transcription & Phoneme Visualizer -->
								<div class="stage-transcription">
									<div class="stage-tag-bar">
										<Mic size={14} class="stage-icon" />
										<span>ACOUSTIC PHONEME TIME-ALIGNMENT</span>
									</div>
									<div class="phoneme-stream">
										<div class="phoneme-token active">
											<span class="char">/k/</span>
											<span class="word">computational</span>
											<span class="ms">12ms</span>
										</div>
										<div class="phoneme-token active">
											<span class="char">/r/</span>
											<span class="word">crystals</span>
											<span class="ms">18ms</span>
										</div>
										<div class="phoneme-token">
											<span class="char">/æ/</span>
											<span class="word">accelerated</span>
											<span class="ms">22ms</span>
										</div>
										<div class="phoneme-token">
											<span class="char">/n/</span>
											<span class="word">networks</span>
											<span class="ms">16ms</span>
										</div>
									</div>
									<div class="phoneme-status">
										<span>SPEECH RATE: 148 WPM</span>
										<span class="accent">0.02% ERROR BOUND</span>
										<span>DIARIZATION: 2 SPEAKERS</span>
									</div>
								</div>
							{:else if activePillar === 1}
								<!-- Retention & Highlight Detection Visualizer -->
								<div class="stage-retention">
									<div class="stage-tag-bar">
										<Zap size={14} class="stage-icon" />
										<span>RETENTION PREDICTION CURVE // 00:00 — 00:60</span>
									</div>
									<!-- Synthetic retention graph with peak marker -->
									<div class="retention-chart">
										<div class="chart-y-axis">
											<span>100%</span>
											<span>75%</span>
											<span>50%</span>
										</div>
										<div class="chart-svg-box">
											<svg viewBox="0 0 500 120" class="curve-svg" preserveAspectRatio="none">
												<!-- Baseline dropoff line -->
												<path
													d="M0,20 Q120,60 250,90 T500,110"
													fill="none"
													stroke="#333340"
													stroke-width="1.5"
													stroke-dasharray="4 4"
												/>
												<!-- Cutflow optimized hook retention curve -->
												<path
													d="M0,15 Q80,10 160,18 T320,25 Q420,30 500,38"
													fill="none"
													stroke="var(--color-lime)"
													stroke-width="2.5"
												/>
												<!-- Peak hook indicator circle -->
												<circle cx="160" cy="18" r="5" fill="var(--color-lime)" />
											</svg>
											<div class="hook-marker-pin" style="left: 32%;">
												<div class="pin-label">VIRAL HOOK TRIGGER</div>
												<div class="pin-value">98.4% RETENTION</div>
											</div>
										</div>
									</div>
								</div>
							{:else if activePillar === 2}
								<!-- Animated Caption Typography Visualizer -->
								<div class="stage-typography">
									<div class="stage-tag-bar">
										<Type size={14} class="stage-icon" />
										<span>VECTOR KINETIC SPRING ENGINE (60 FPS)</span>
									</div>
									<div class="caption-specimen-grid">
										<div class="specimen-card active">
											<span class="style-name">HYPE CONDENSED</span>
											<div class="sample-text hype-font">THIS CHANGES EVERYTHING</div>
										</div>
										<div class="specimen-card">
											<span class="style-name">EDITORIAL SERIF</span>
											<div class="sample-text serif-font">The architecture of thought.</div>
										</div>
										<div class="specimen-card">
											<span class="style-name">CYBER MONOSPACE</span>
											<div class="sample-text mono-font">&gt; COMPUTATIONAL CRYSTAL</div>
										</div>
									</div>
								</div>
							{:else}
								<!-- Safe Zone Vertical Reframing Visualizer -->
								<div class="stage-safezone">
									<div class="stage-tag-bar">
										<Maximize size={14} class="stage-icon" />
										<span>9:16 SOCIAL SAFE-ZONE MATRIX</span>
									</div>
									<div class="safezone-demo-box">
										<div class="reframe-frame">
											<div class="speaker-focal-point">
												<div class="focal-crosshair"></div>
												<span>FACE TRACK FOCAL POINT</span>
											</div>
											<div class="platform-safe-margin top">TOP SYSTEM UI // SAFE</div>
											<div class="platform-safe-margin bottom">CAPTION SAFE AREA (NO OVERLAPS)</div>
											<div class="platform-safe-margin right">ENGAGEMENT ICONS // EXCLUDED</div>
										</div>
									</div>
								</div>
							{/if}
						</div>

						<div class="deep-dive-footer">
							<div class="spec-technical">
								<Cpu size={14} />
								<span>{pillars[activePillar].technicalSpec}</span>
							</div>
							<a href="/editor" class="deep-dive-cta">
								<span>Launch in Editor</span>
								<ChevronRight size={14} />
							</a>
						</div>
					</div>
				{/key}
			</div>
		</div>
	</div>
</section>

<style>
	.capabilities-section {
		padding: 6rem 1.5rem;
		background: #08080c;
		border-bottom: 1px solid var(--border-subtle);
		position: relative;
	}

	.capabilities-container {
		max-width: 1320px;
		margin: 0 auto;
	}

	/* Section Header */
	.section-meta-bar {
		display: flex;
		justify-content: space-between;
		align-items: flex-end;
		padding-bottom: 1.5rem;
		border-bottom: 1px solid var(--border-subtle);
		margin-bottom: 3rem;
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

	.spec-note {
		font-family: var(--font-mono);
		font-size: 0.75rem;
		color: var(--text-muted);
	}

	/* Asymmetrical Pillars Layout */
	.pillars-layout {
		display: grid;
		grid-template-columns: 380px 1fr;
		gap: 2rem;
		align-items: stretch;
	}

	@media (max-width: 980px) {
		.pillars-layout {
			grid-template-columns: 1fr;
		}
	}

	/* Left Navigation Column */
	.pillar-nav-column {
		display: flex;
		flex-direction: column;
		gap: 0.75rem;
	}

	.pillar-nav-card {
		background: #0e0e14;
		border: 1px solid var(--border-subtle);
		padding: 1.25rem 1.25rem;
		border-radius: var(--radius-xs);
		text-align: left;
		cursor: pointer;
		position: relative;
		transition: all var(--duration-fast) var(--ease-editorial);
		display: flex;
		flex-direction: column;
		gap: 0.5rem;
	}

	.pillar-nav-card:hover {
		border-color: var(--border-medium);
		background: #14141c;
	}

	.pillar-nav-card.active {
		border-color: var(--color-lime);
		background: #151520;
		box-shadow: inset 3px 0 0 var(--color-lime);
	}

	.card-head {
		display: flex;
		justify-content: space-between;
		align-items: center;
	}

	.pillar-code {
		font-family: var(--font-mono);
		font-size: 0.625rem;
		color: var(--text-muted);
	}

	.pillar-nav-card.active .pillar-code {
		color: var(--color-lime);
	}

	.pillar-badge {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		background: rgba(255, 255, 255, 0.04);
		padding: 2px 6px;
		color: var(--text-secondary);
		border-radius: 1px;
	}

	.pillar-nav-card.active .pillar-badge {
		background: var(--color-lime-dim);
		color: var(--color-lime);
	}

	.pillar-nav-title {
		font-family: var(--font-display);
		font-size: 1.25rem;
		font-weight: 700;
		color: var(--text-primary);
		text-transform: uppercase;
		letter-spacing: 0.02em;
		line-height: 1.15;
	}

	.card-arrow {
		position: absolute;
		right: 1.25rem;
		bottom: 1.25rem;
		color: var(--text-dim);
		transition: transform 0.2s ease, color 0.2s ease;
	}

	.pillar-nav-card.active .card-arrow {
		color: var(--color-lime);
		transform: translateX(3px);
	}

	/* Right Expanded Deep-Dive Viewer */
	.pillar-display-column {
		background: #0d0d14;
		border: 1px solid var(--border-medium);
		border-radius: var(--radius-xs);
		position: relative;
	}

	.deep-dive-card {
		padding: 2rem;
		display: flex;
		flex-direction: column;
		gap: 1.5rem;
		height: 100%;
		justify-content: space-between;
	}

	.deep-dive-header {
		display: flex;
		justify-content: space-between;
		align-items: center;
		padding-bottom: 1rem;
		border-bottom: 1px solid var(--border-subtle);
	}

	.header-tags {
		display: flex;
		gap: 0.5rem;
	}

	.spec-tag {
		font-family: var(--font-mono);
		font-size: 0.6875rem;
		background: rgba(255, 255, 255, 0.05);
		color: var(--text-secondary);
		padding: 2px 6px;
		border: 1px solid var(--border-subtle);
	}

	.channel-readout {
		font-family: var(--font-mono);
		font-size: 0.6875rem;
		color: var(--text-muted);
	}

	.deep-dive-headline {
		font-family: var(--font-display);
		font-size: clamp(1.6rem, 2.8vw, 2.25rem);
		font-weight: 800;
		color: var(--text-primary);
		line-height: 1.1;
		text-transform: uppercase;
	}

	.deep-dive-body {
		font-size: 1rem;
		color: var(--text-secondary);
		line-height: 1.6;
		max-width: 680px;
	}

	/* Technical Preview Stages */
	.technical-preview-stage {
		background: #060609;
		border: 1px solid var(--border-subtle);
		border-radius: var(--radius-xs);
		padding: 1.25rem;
		margin: 0.5rem 0;
	}

	.stage-tag-bar {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		font-family: var(--font-mono);
		font-size: 0.625rem;
		color: var(--text-dim);
		margin-bottom: 1rem;
		letter-spacing: 0.06em;
	}

	:global(.stage-icon) {
		color: var(--color-lime);
	}

	/* Stage 1: Transcription */
	.phoneme-stream {
		display: flex;
		flex-wrap: wrap;
		gap: 0.65rem;
		margin-bottom: 1rem;
	}

	.phoneme-token {
		display: flex;
		flex-direction: column;
		background: #111118;
		border: 1px solid var(--border-subtle);
		padding: 6px 10px;
		border-radius: var(--radius-xs);
		font-family: var(--font-mono);
	}

	.phoneme-token.active {
		border-color: var(--color-lime-border);
		background: var(--color-lime-dim);
	}

	.phoneme-token .char {
		font-size: 0.75rem;
		color: var(--color-lime);
		font-weight: 700;
	}

	.phoneme-token .word {
		font-size: 0.8125rem;
		color: var(--text-primary);
	}

	.phoneme-token .ms {
		font-size: 0.5625rem;
		color: var(--text-muted);
	}

	.phoneme-status {
		display: flex;
		gap: 1.25rem;
		font-family: var(--font-mono);
		font-size: 0.6875rem;
		color: var(--text-muted);
		border-top: 1px solid var(--border-subtle);
		padding-top: 0.65rem;
		flex-wrap: wrap;
	}

	.phoneme-status .accent {
		color: var(--color-lime);
	}

	/* Stage 2: Retention */
	.retention-chart {
		display: flex;
		gap: 0.75rem;
		height: 140px;
		position: relative;
	}

	.chart-y-axis {
		display: flex;
		flex-direction: column;
		justify-content: space-between;
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		color: var(--text-dim);
		padding-bottom: 6px;
	}

	.chart-svg-box {
		flex: 1;
		position: relative;
		height: 100%;
	}

	.curve-svg {
		width: 100%;
		height: 100%;
	}

	.hook-marker-pin {
		position: absolute;
		top: 0;
		transform: translateX(-50%);
		background: #000;
		border: 1px solid var(--color-lime);
		padding: 4px 8px;
		border-radius: var(--radius-xs);
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		box-shadow: 0 4px 12px rgba(0,0,0,0.8);
	}

	.pin-label {
		color: var(--color-lime);
		font-weight: 700;
	}

	.pin-value {
		color: var(--text-primary);
	}

	/* Stage 3: Typography */
	.caption-specimen-grid {
		display: grid;
		grid-template-columns: repeat(3, 1fr);
		gap: 0.75rem;
	}

	@media (max-width: 640px) {
		.caption-specimen-grid {
			grid-template-columns: 1fr;
		}
	}

	.specimen-card {
		background: #111118;
		border: 1px solid var(--border-subtle);
		padding: 1rem;
		border-radius: var(--radius-xs);
	}

	.specimen-card.active {
		border-color: var(--color-lime-border);
		background: rgba(212, 255, 0, 0.03);
	}

	.style-name {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		color: var(--text-muted);
		display: block;
		margin-bottom: 0.5rem;
	}

	.sample-text {
		font-size: 1rem;
		line-height: 1.2;
	}

	.hype-font {
		font-family: var(--font-display);
		font-weight: 800;
		color: var(--color-lime);
		text-transform: uppercase;
	}

	.serif-font {
		font-family: Georgia, serif;
		font-style: italic;
		color: #ffffff;
	}

	.mono-font {
		font-family: var(--font-mono);
		color: #00e5ff;
		font-size: 0.8125rem;
	}

	/* Stage 4: Safezone */
	.safezone-demo-box {
		height: 160px;
		display: flex;
		align-items: center;
		justify-content: center;
		position: relative;
	}

	.reframe-frame {
		width: 140px;
		height: 100%;
		border: 1.5px dashed var(--color-lime);
		position: relative;
		display: flex;
		flex-direction: column;
		justify-content: space-between;
		padding: 4px;
	}

	.speaker-focal-point {
		position: absolute;
		top: 35%;
		left: 50%;
		transform: translate(-50%, -50%);
		text-align: center;
		font-family: var(--font-mono);
		font-size: 0.45rem;
		color: var(--color-lime);
	}

	.focal-crosshair {
		width: 18px;
		height: 18px;
		border: 1px solid var(--color-lime);
		border-radius: 50%;
		margin: 0 auto 2px;
	}

	.platform-safe-margin {
		font-family: var(--font-mono);
		font-size: 0.45rem;
		background: rgba(255, 0, 80, 0.15);
		color: #ff5070;
		padding: 2px;
		text-align: center;
	}

	.platform-safe-margin.right {
		position: absolute;
		right: 2px;
		top: 30%;
		bottom: 25%;
		width: 28px;
		writing-mode: vertical-rl;
		font-size: 0.4rem;
	}

	/* Deep Dive Footer */
	.deep-dive-footer {
		display: flex;
		justify-content: space-between;
		align-items: center;
		padding-top: 1rem;
		border-top: 1px solid var(--border-subtle);
		flex-wrap: wrap;
		gap: 1rem;
	}

	.spec-technical {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		font-family: var(--font-mono);
		font-size: 0.75rem;
		color: var(--text-secondary);
	}

	.deep-dive-cta {
		display: inline-flex;
		align-items: center;
		gap: 0.35rem;
		color: var(--color-lime);
		font-family: var(--font-mono);
		font-size: 0.8125rem;
		text-decoration: none;
		font-weight: 600;
	}

	.deep-dive-cta:hover {
		text-decoration: underline;
	}
</style>
