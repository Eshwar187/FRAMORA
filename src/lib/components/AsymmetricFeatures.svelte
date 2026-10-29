<script lang="ts">
	import { Cpu, Target, FastForward, Sliders, HardDrive, Radio, CornerDownRight, CheckCircle2 } from 'lucide-svelte';
</script>

<section id="features" class="asymmetric-section" aria-labelledby="features-title">
	<div class="asymmetric-container">
		<!-- Section Header -->
		<div class="section-meta-bar">
			<div class="meta-left">
				<span class="pillar-marker">ARCHITECTURE 02</span>
				<h2 id="features-title" class="section-title">ENGINEERING MATRIX</h2>
			</div>
			<div class="meta-right">
				<span class="spec-note">// HARDWARE ACCELERATED RE-FRAMING & EXTRACTION</span>
			</div>
		</div>

		<!-- Asymmetrical Editorial Layout: 2 Dominant Staggered Blocks -->
		<div class="editorial-grid">
			<!-- Feature 01: Large Panoramic Banner -->
			<div class="editorial-feature-block large-block">
				<div class="block-blueprint-lines"></div>
				<div class="block-content">
					<div class="block-meta">
						<span class="code-badge">MODULE 01</span>
						<span class="technical-hash">SHA-256 // CAM-TRACK-CV</span>
					</div>

					<div class="block-headline-row">
						<h3 class="feature-headline">
							AUTONOMOUS SPEAKER ISOLATION & DYNAMIC PAN-SCAN
						</h3>
						<span class="confidence-tag">99.2% RECOGNITION</span>
					</div>

					<p class="feature-description">
						Traditional crop tools simply place a 9:16 rectangle in the center, constantly cutting off hand gestures, slides, and multi-speaker exchanges. Cutflow's computer vision continuously tracks facial landmarks, torso orientation, and acoustic directional azimuth to compute buttery smooth virtual camera pan curves.
					</p>

					<div class="feature-specs-row">
						<div class="spec-cell">
							<span class="spec-name">Tracking Algorithm</span>
							<span class="spec-val">Dual-Head ResNet + Kalman Smoother</span>
						</div>
						<div class="spec-cell">
							<span class="spec-name">Transition Smoothing</span>
							<span class="spec-val">Cubic Hermite Splines (Zero Jerk)</span>
						</div>
						<div class="spec-cell">
							<span class="spec-name">Multi-Speaker Mode</span>
							<span class="spec-val">Dynamic Split-Screen / Turn-Switch</span>
						</div>
					</div>
				</div>

				<div class="block-visual-preview">
					<div class="tracking-schematic">
						<div class="schematic-axis-x"></div>
						<div class="schematic-axis-y"></div>
						<div class="schematic-box">
							<span class="crosshair-center"></span>
							<span class="box-tag">VIRTUAL CAM 35mm f/1.4</span>
						</div>
						<div class="schematic-data">
							<span>X: 1842px</span>
							<span>Y: 960px</span>
							<span>VELOCITY: 0.12 px/ms</span>
						</div>
					</div>
				</div>
			</div>

			<!-- Split Asymmetric Row: Feature 02 & Feature 03 -->
			<div class="split-asymmetric-row">
				<!-- Feature 02 -->
				<div class="editorial-feature-block split-block">
					<div class="block-content">
						<div class="block-meta">
							<span class="code-badge">MODULE 02</span>
							<span class="technical-hash">AUDIO-CADENCE-v2</span>
						</div>

						<h3 class="feature-headline">
							MICRO-SILENCE REMOVAL & BEAT-LOCKED CADENCE
						</h3>

						<p class="feature-description">
							Eradicate dead air, breath pauses, and filler syllables ("um", "ah", stutter loops) with sub-frame acoustic precision. Cutflow analyzes the natural rhythm of the speaker to compress pauses without creating an unnatural robotic timbre.
						</p>

						<ul class="technical-checklist">
							<li>
								<CheckCircle2 size={14} class="check-lime" />
								<span>Zero robotic formant shift or pitch distortion</span>
							</li>
							<li>
								<CheckCircle2 size={14} class="check-lime" />
								<span>Automatic ducking of background noise & room echo</span>
							</li>
							<li>
								<CheckCircle2 size={14} class="check-lime" />
								<span>Beat-drop alignment for viral audio transitions</span>
							</li>
						</ul>
					</div>
				</div>

				<!-- Feature 03 -->
				<div class="editorial-feature-block split-block">
					<div class="block-content">
						<div class="block-meta">
							<span class="code-badge">MODULE 03</span>
							<span class="technical-hash">GPU-NVENC-CLUSTER</span>
						</div>

						<h3 class="feature-headline">
							MULTI-PLATFORM COLOR & BITRATE MASTERING
						</h3>

						<p class="feature-description">
							Every platform compresses video differently. Cutflow renders bespoke profiles: TikTok High-Profile 1080x1920 @ 18Mbps, Instagram Reels BT.709 color-corrected 30fps, and YouTube Shorts 60fps HDR without banding.
						</p>

						<div class="preset-pill-grid">
							<div class="preset-item">
								<span class="platform">TIKTOK</span>
								<span class="preset-detail">H.265 // 1080x1920 // 60fps</span>
							</div>
							<div class="preset-item">
								<span class="platform">IG REELS</span>
								<span class="preset-detail">H.264 // 1080x1920 // 30fps DCI-P3</span>
							</div>
							<div class="preset-item">
								<span class="platform">YT SHORTS</span>
								<span class="preset-detail">AV1 // 2160x3840 // HDR10</span>
							</div>
						</div>
					</div>
				</div>
			</div>
		</div>
	</div>
</section>

<style>
	.asymmetric-section {
		padding: 6rem 1.5rem;
		background: #07070a;
		border-bottom: 1px solid var(--border-subtle);
		position: relative;
	}

	.asymmetric-container {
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

	/* Editorial Grid */
	.editorial-grid {
		display: flex;
		flex-direction: column;
		gap: 2rem;
	}

	.editorial-feature-block {
		background: #0b0b10;
		border: 1px solid var(--border-subtle);
		border-radius: var(--radius-xs);
		position: relative;
		overflow: hidden;
		transition: border-color 0.2s ease;
	}

	.editorial-feature-block:hover {
		border-color: var(--border-medium);
	}

	/* Large 2-Column Block */
	.large-block {
		display: grid;
		grid-template-columns: 1.4fr 1fr;
		min-height: 380px;
	}

	@media (max-width: 900px) {
		.large-block {
			grid-template-columns: 1fr;
		}
	}

	.block-blueprint-lines {
		position: absolute;
		inset: 0;
		background-image: linear-gradient(rgba(255, 255, 255, 0.015) 1px, transparent 1px);
		background-size: 100% 24px;
		pointer-events: none;
	}

	.block-content {
		padding: 2.5rem;
		display: flex;
		flex-direction: column;
		gap: 1.25rem;
		position: relative;
		z-index: 2;
	}

	.block-meta {
		display: flex;
		align-items: center;
		gap: 0.75rem;
	}

	.code-badge {
		font-family: var(--font-mono);
		font-size: 0.625rem;
		background: var(--color-lime-dim);
		color: var(--color-lime);
		border: 1px solid var(--color-lime-border);
		padding: 2px 6px;
		font-weight: 700;
	}

	.technical-hash {
		font-family: var(--font-mono);
		font-size: 0.625rem;
		color: var(--text-dim);
	}

	.block-headline-row {
		display: flex;
		justify-content: space-between;
		align-items: flex-start;
		gap: 1rem;
		flex-wrap: wrap;
	}

	.feature-headline {
		font-family: var(--font-display);
		font-size: clamp(1.6rem, 2.8vw, 2.2rem);
		font-weight: 800;
		text-transform: uppercase;
		color: var(--text-primary);
		line-height: 1.1;
		flex: 1;
	}

	.confidence-tag {
		font-family: var(--font-mono);
		font-size: 0.625rem;
		background: rgba(255, 255, 255, 0.05);
		color: var(--text-secondary);
		padding: 3px 8px;
		border: 1px solid var(--border-subtle);
		white-space: nowrap;
	}

	.feature-description {
		font-size: 1rem;
		color: var(--text-secondary);
		line-height: 1.6;
		max-width: 640px;
	}

	.feature-specs-row {
		display: grid;
		grid-template-columns: repeat(3, 1fr);
		gap: 1rem;
		padding-top: 1.5rem;
		border-top: 1px solid var(--border-subtle);
		margin-top: auto;
	}

	@media (max-width: 640px) {
		.feature-specs-row {
			grid-template-columns: 1fr;
		}
	}

	.spec-cell {
		display: flex;
		flex-direction: column;
		gap: 0.25rem;
	}

	.spec-name {
		font-family: var(--font-mono);
		font-size: 0.625rem;
		color: var(--text-muted);
		text-transform: uppercase;
	}

	.spec-val {
		font-family: var(--font-mono);
		font-size: 0.75rem;
		color: var(--text-primary);
		font-weight: 600;
	}

	/* Large Block Visual Preview */
	.block-visual-preview {
		background: #06060a;
		border-left: 1px solid var(--border-subtle);
		display: flex;
		align-items: center;
		justify-content: center;
		padding: 2rem;
		position: relative;
	}

	.tracking-schematic {
		width: 220px;
		height: 220px;
		border: 1px solid rgba(255, 255, 255, 0.1);
		position: relative;
		display: flex;
		align-items: center;
		justify-content: center;
	}

	.schematic-axis-x {
		position: absolute;
		top: 50%;
		left: 0;
		right: 0;
		height: 1px;
		background: rgba(255, 255, 255, 0.06);
	}

	.schematic-axis-y {
		position: absolute;
		left: 50%;
		top: 0;
		bottom: 0;
		width: 1px;
		background: rgba(255, 255, 255, 0.06);
	}

	.schematic-box {
		width: 130px;
		height: 160px;
		border: 1.5px solid var(--color-lime);
		position: relative;
		display: flex;
		align-items: center;
		justify-content: center;
		box-shadow: 0 0 20px var(--color-lime-glow);
	}

	.crosshair-center {
		width: 8px;
		height: 8px;
		border-radius: 50%;
		background: var(--color-lime);
	}

	.box-tag {
		position: absolute;
		bottom: 4px;
		font-family: var(--font-mono);
		font-size: 0.45rem;
		color: var(--color-lime);
	}

	.schematic-data {
		position: absolute;
		bottom: -24px;
		left: 0;
		right: 0;
		display: flex;
		justify-content: space-between;
		font-family: var(--font-mono);
		font-size: 0.5rem;
		color: var(--text-dim);
	}

	/* Split Row */
	.split-asymmetric-row {
		display: grid;
		grid-template-columns: 1fr 1fr;
		gap: 2rem;
	}

	@media (max-width: 880px) {
		.split-asymmetric-row {
			grid-template-columns: 1fr;
		}
	}

	.split-block {
		min-height: 320px;
	}

	.technical-checklist {
		list-style: none;
		display: flex;
		flex-direction: column;
		gap: 0.65rem;
		margin-top: 0.5rem;
	}

	.technical-checklist li {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		font-size: 0.875rem;
		color: var(--text-secondary);
	}

	:global(.check-lime) {
		color: var(--color-lime);
		flex-shrink: 0;
	}

	.preset-pill-grid {
		display: flex;
		flex-direction: column;
		gap: 0.5rem;
		margin-top: 0.5rem;
	}

	.preset-item {
		display: flex;
		justify-content: space-between;
		align-items: center;
		padding: 0.65rem 0.85rem;
		background: #07070b;
		border: 1px solid var(--border-subtle);
		border-radius: var(--radius-xs);
		font-family: var(--font-mono);
	}

	.preset-item .platform {
		font-size: 0.75rem;
		font-weight: 700;
		color: var(--color-lime);
	}

	.preset-item .preset-detail {
		font-size: 0.6875rem;
		color: var(--text-muted);
	}
</style>
