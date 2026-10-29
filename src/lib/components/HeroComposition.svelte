<script lang="ts">
	import { ArrowUpRight, Play, Sparkles, Volume2, Maximize2, Zap, Flame, Check } from 'lucide-svelte';
	import WaveformVisualizer from './WaveformVisualizer.svelte';

	let isPlaying = $state(true);
	let activeWordIndex = $state(0);
	let scrubberPosition = $state(42);

	const words = [
		{ text: 'WE', emphasis: false },
		{ text: 'ARE', emphasis: false },
		{ text: 'GROWING', emphasis: true },
		{ text: 'COMPUTATIONAL', emphasis: false },
		{ text: 'CRYSTALS', emphasis: true }
	];

	// Animate caption words sequentially
	$effect(() => {
		if (!isPlaying) return;
		const timer = setInterval(() => {
			activeWordIndex = (activeWordIndex + 1) % words.length;
			scrubberPosition = ((scrubberPosition + 2) % 95) + 5;
		}, 650);

		return () => clearInterval(timer);
	});

	// Subtle mouse parallax state
	let tiltX = $state(0);
	let tiltY = $state(0);

	function handleMouseMove(e: MouseEvent) {
		const rect = (e.currentTarget as HTMLElement).getBoundingClientRect();
		const x = (e.clientX - rect.left) / rect.width - 0.5;
		const y = (e.clientY - rect.top) / rect.height - 0.5;
		tiltX = x * 8; // subtle degrees
		tiltY = y * -8;
	}

	function handleMouseLeave() {
		tiltX = 0;
		tiltY = 0;
	}
</script>

<!-- svelte-ignore a11y_no_static_element_interactions -->
<div
	class="composition-wrapper"
	onmousemove={handleMouseMove}
	onmouseleave={handleMouseLeave}
	style="--tilt-x: {tiltX}deg; --tilt-y: {tiltY}deg;"
>
	<!-- Studio Canvas Matrix Header -->
	<div class="canvas-telemetry">
		<div class="telemetry-item">
			<span class="mono-label">SOURCE:</span>
			<span class="mono-val">RED MONSTRO 8K // RAW</span>
		</div>
		<div class="telemetry-item">
			<span class="mono-label">ASPECT:</span>
			<span class="mono-val">16:9 &rarr; 9:16 PUNCH-IN</span>
		</div>
		<div class="telemetry-item">
			<span class="mono-label">LATENCY:</span>
			<span class="mono-val accent">14.2ms GPU SYNC</span>
		</div>
		<div class="telemetry-item hide-mobile">
			<span class="mono-label">COLOR:</span>
			<span class="mono-val">ACEScc // DCI-P3</span>
		</div>
	</div>

	<!-- Main Art-Directed Workspace Canvas -->
	<div class="composition-canvas">
		<!-- Raw Source Video Canvas (Wide 16:9 context) -->
		<div class="source-footage-container">
			<div class="footage-bg">
				<!-- Cinematic dark stage lighting simulation with stylized vector grid and speaker silhouette -->
				<div class="studio-lighting-mesh"></div>
				<div class="anamorphic-flare"></div>

				<!-- Visual Speaker Simulation with tracking bounding box -->
				<div class="speaker-stage">
					<div class="speaker-silhouette">
						<!-- Technical AI tracking crosshairs overlay -->
						<div class="tracking-box">
							<span class="corner tl"></span>
							<span class="corner tr"></span>
							<span class="corner bl"></span>
							<span class="corner br"></span>
							<div class="tracking-tag">
								<span class="pulse-tag"></span>
								<span>TARGET: SPEAKER_A // CONFIDENCE 99.4%</span>
							</div>
						</div>
						<!-- Stylized avatar silhouette with audio glow -->
						<div class="speaker-avatar">
							<div class="avatar-glow"></div>
							<div class="avatar-head"></div>
							<div class="avatar-shoulders"></div>
						</div>
					</div>
				</div>

				<!-- Source Footage Telemetry Watermarks -->
				<div class="footage-top-bar">
					<div class="rec-flag">
						<span class="rec-dot"></span>
						<span>PLAYING RAW [ 00:14:32:18 ]</span>
					</div>
					<div class="cam-stats">
						<span>SHUTTER 180°</span>
						<span>ISO 800</span>
						<span>F/1.8</span>
					</div>
				</div>

				<!-- Safe-zone reframe lines overlay -->
				<div class="safe-zone-overlay">
					<div class="safe-zone-916">
						<span class="zone-label">9:16 SMART VERTICAL CROP</span>
					</div>
				</div>
			</div>
		</div>

		<!-- Foreground: 9:16 Portrait Viral Short Preview (Floating Layer) -->
		<div class="vertical-short-device">
			<div class="device-bezel">
				<div class="device-camera-notch"></div>

				<!-- Device Inner Screen -->
				<div class="short-screen">
					<!-- Active video scene in 9:16 -->
					<div class="short-video-stage">
						<div class="screen-flare"></div>
						<!-- Centered punched-in speaker -->
						<div class="short-speaker">
							<div class="short-speaker-head"></div>
							<div class="short-speaker-torso"></div>
						</div>

						<!-- Live Hook Intelligence Badge -->
						<div class="viral-score-floating">
							<Flame size={12} class="fire-icon" />
							<span>98.4% VIRAL INTENT</span>
						</div>

						<!-- Kinetic Auto-Captions Display -->
						<div class="kinetic-captions-box">
							<div class="caption-line">
								{#each words as item, i}
									<span
										class="caption-word"
										class:active={i === activeWordIndex}
										class:highlight={item.emphasis}
									>
										{item.text}
									</span>
								{/each}
							</div>
							<div class="caption-subtext">
								<span class="audio-sync-tag">PHONEME LOCKED // ±0.0ms</span>
							</div>
						</div>

						<!-- Social UI Overlay Mock (Subtle, high-contrast) -->
						<div class="social-side-actions">
							<div class="side-pill">
								<div class="pill-dot"></div>
								<span>148K</span>
							</div>
							<div class="side-pill">
								<div class="pill-dot"></div>
								<span>4.8K</span>
							</div>
							<div class="side-pill">
								<div class="pill-dot"></div>
								<span>12K</span>
							</div>
						</div>

						<!-- Lower audio sync indicator -->
						<div class="short-progress-bar">
							<div class="bar-fill" style="width: {scrubberPosition}%"></div>
						</div>
					</div>
				</div>
			</div>
		</div>

		<!-- Interactive Clip Detection Floating Card (Asymmetric Layer) -->
		<div class="clip-selector-panel">
			<div class="panel-header">
				<span class="mono-tag">// AI DETECTED VIRAL HOOKS</span>
				<span class="badge-count">3 CLIPS READY</span>
			</div>
			<div class="detected-clips-list">
				<div class="clip-item selected">
					<div class="clip-index">01</div>
					<div class="clip-meta">
						<div class="clip-title">The Computational Crystals Paradox</div>
						<div class="clip-stats">
							<span class="time">00:14:32 — 00:15:18</span>
							<span class="retention-score">98.4% RETENTION</span>
						</div>
					</div>
					<div class="clip-status">
						<span class="status-indicator active"></span>
					</div>
				</div>

				<div class="clip-item">
					<div class="clip-index">02</div>
					<div class="clip-meta">
						<div class="clip-title">Why Compilers Are Obsolete</div>
						<div class="clip-stats">
							<span class="time">00:32:05 — 00:32:48</span>
							<span class="retention-score dim">94.1% RETENTION</span>
						</div>
					</div>
					<div class="clip-status">
						<span class="status-indicator"></span>
					</div>
				</div>

				<div class="clip-item">
					<div class="clip-index">03</div>
					<div class="clip-meta">
						<div class="clip-title">The Secret Geometry of Attention</div>
						<div class="clip-stats">
							<span class="time">01:04:19 — 01:05:03</span>
							<span class="retention-score dim">91.8% RETENTION</span>
						</div>
					</div>
					<div class="clip-status">
						<span class="status-indicator"></span>
					</div>
				</div>
			</div>
		</div>
	</div>

	<!-- Bottom Timeline Strip with Audio Waveform -->
	<div class="composition-timeline-strip">
		<div class="timeline-controls">
			<button
				type="button"
				class="play-toggle"
				onclick={() => (isPlaying = !isPlaying)}
				aria-label={isPlaying ? 'Pause studio preview' : 'Play studio preview'}
			>
				{#if isPlaying}
					<span class="pause-bars"></span>
				{:else}
					<Play size={14} fill="var(--color-lime)" />
				{/if}
			</button>
			<div class="timeline-timecode">
				<span class="active-tc">00:14:48:12</span>
				<span class="total-tc">/ 02:44:19:00</span>
			</div>
			<div class="hook-alert">
				<Zap size={13} class="zap-icon" />
				<span>VIRAL PEAK: HIGHEST EMOTIONAL INTENSITY</span>
			</div>
		</div>

		<WaveformVisualizer
			isPlaying={isPlaying}
			activePercent={scrubberPosition}
			height={44}
			onseek={(p) => (scrubberPosition = p)}
		/>
	</div>
</div>

<style>
	.composition-wrapper {
		width: 100%;
		background: #08080b;
		border: 1px solid var(--border-medium);
		border-radius: var(--radius-sm);
		overflow: hidden;
		position: relative;
		box-shadow: 0 24px 60px rgba(0, 0, 0, 0.7);
		transform: perspective(1200px) rotateX(var(--tilt-y, 0deg)) rotateY(var(--tilt-x, 0deg));
		transition: transform 0.2s cubic-bezier(0.2, 0, 0, 1), box-shadow 0.3s ease;
	}

	.composition-wrapper:hover {
		box-shadow: 0 32px 80px rgba(0, 0, 0, 0.85), 0 0 40px rgba(212, 255, 0, 0.04);
	}

	/* Telemetry Header */
	.canvas-telemetry {
		display: flex;
		align-items: center;
		justify-content: space-between;
		padding: 0.65rem 1.25rem;
		background: #0d0d12;
		border-bottom: 1px solid var(--border-subtle);
		font-family: var(--font-mono);
		font-size: 0.6875rem;
	}

	.telemetry-item {
		display: flex;
		align-items: center;
		gap: 0.4rem;
	}

	.mono-label {
		color: var(--text-dim);
	}

	.mono-val {
		color: var(--text-secondary);
	}

	.mono-val.accent {
		color: var(--color-lime);
	}

	@media (max-width: 640px) {
		.hide-mobile {
			display: none;
		}
	}

	/* Canvas Stage */
	.composition-canvas {
		position: relative;
		min-height: 480px;
		background: #050507;
		display: flex;
		align-items: center;
		justify-content: center;
		overflow: hidden;
		padding: 2rem;
	}

	@media (max-width: 900px) {
		.composition-canvas {
			min-height: 520px;
			padding: 1rem;
		}
	}

	/* Source Footage Container */
	.source-footage-container {
		position: absolute;
		top: 0;
		left: 0;
		right: 0;
		bottom: 0;
		overflow: hidden;
	}

	.footage-bg {
		width: 100%;
		height: 100%;
		position: relative;
		background: radial-gradient(circle at 40% 40%, #15151e 0%, #08080c 70%, #030305 100%);
	}

	.studio-lighting-mesh {
		position: absolute;
		inset: 0;
		background-image: 
			linear-gradient(rgba(255, 255, 255, 0.02) 1px, transparent 1px),
			linear-gradient(90deg, rgba(255, 255, 255, 0.02) 1px, transparent 1px);
		background-size: 32px 32px;
	}

	.anamorphic-flare {
		position: absolute;
		top: 35%;
		left: 10%;
		width: 80%;
		height: 1px;
		background: linear-gradient(90deg, transparent, rgba(212, 255, 0, 0.15), rgba(255, 255, 255, 0.4), rgba(212, 255, 0, 0.15), transparent);
		filter: blur(1px);
	}

	.footage-top-bar {
		position: absolute;
		top: 1rem;
		left: 1.25rem;
		right: 1.25rem;
		display: flex;
		justify-content: space-between;
		font-family: var(--font-mono);
		font-size: 0.65rem;
		color: var(--text-muted);
		z-index: 2;
	}

	.rec-flag {
		display: flex;
		align-items: center;
		gap: 0.4rem;
		color: #ff334b;
	}

	.rec-dot {
		width: 6px;
		height: 6px;
		background: #ff334b;
		border-radius: 50%;
		animation: blink 1s infinite alternate;
	}

	@keyframes blink {
		0% { opacity: 0.3; }
		100% { opacity: 1; }
	}

	.cam-stats {
		display: flex;
		gap: 1rem;
	}

	/* Speaker Silhouette & AI Tracking */
	.speaker-stage {
		position: absolute;
		top: 50%;
		left: 32%;
		transform: translate(-50%, -50%);
	}

	.speaker-silhouette {
		position: relative;
		width: 220px;
		height: 280px;
		display: flex;
		align-items: center;
		justify-content: center;
	}

	.tracking-box {
		position: absolute;
		inset: -12px;
		border: 1px dashed rgba(212, 255, 0, 0.4);
		pointer-events: none;
	}

	.corner {
		position: absolute;
		width: 10px;
		height: 10px;
		border-color: var(--color-lime);
		border-style: solid;
	}
	.corner.tl { top: -2px; left: -2px; border-width: 2px 0 0 2px; }
	.corner.tr { top: -2px; right: -2px; border-width: 2px 2px 0 0; }
	.corner.bl { bottom: -2px; left: -2px; border-width: 0 0 2px 2px; }
	.corner.br { bottom: -2px; right: -2px; border-width: 0 2px 2px 0; }

	.tracking-tag {
		position: absolute;
		top: -24px;
		left: 0;
		display: flex;
		align-items: center;
		gap: 0.35rem;
		background: var(--color-lime);
		color: var(--color-lime-text);
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		font-weight: 700;
		padding: 2px 6px;
		border-radius: 1px;
		white-space: nowrap;
	}

	.pulse-tag {
		width: 4px;
		height: 4px;
		border-radius: 50%;
		background: #000;
	}

	.speaker-avatar {
		position: relative;
		width: 140px;
		height: 180px;
		display: flex;
		flex-direction: column;
		align-items: center;
	}

	.avatar-glow {
		position: absolute;
		inset: -20px;
		background: radial-gradient(circle, rgba(212, 255, 0, 0.12) 0%, transparent 70%);
	}

	.avatar-head {
		width: 64px;
		height: 74px;
		background: #252532;
		border-radius: 36px 36px 30px 30px;
		border: 1px solid rgba(255, 255, 255, 0.1);
	}

	.avatar-shoulders {
		width: 120px;
		height: 70px;
		background: #1b1b26;
		border-radius: 40px 40px 0 0;
		margin-top: -6px;
		border: 1px solid rgba(255, 255, 255, 0.08);
	}

	/* Safe-zone crop overlay */
	.safe-zone-overlay {
		position: absolute;
		inset: 0;
		display: flex;
		align-items: center;
		justify-content: center;
		pointer-events: none;
	}

	.safe-zone-916 {
		width: 270px;
		height: 94%;
		border: 1px dashed rgba(255, 255, 255, 0.15);
		position: relative;
	}

	.zone-label {
		position: absolute;
		top: 8px;
		left: 8px;
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		color: var(--text-dim);
	}

	/* Foreground 9:16 Device (Portrait Short Preview) */
	.vertical-short-device {
		position: relative;
		z-index: 10;
		width: 240px;
		height: 426px;
		filter: drop-shadow(0 20px 40px rgba(0, 0, 0, 0.9));
		transform: translateY(-8px);
	}

	@media (max-width: 900px) {
		.vertical-short-device {
			width: 220px;
			height: 391px;
		}
	}

	.device-bezel {
		width: 100%;
		height: 100%;
		background: #121218;
		border: 2px solid #2a2a38;
		border-radius: 28px;
		padding: 8px;
		position: relative;
		box-shadow: inset 0 0 10px rgba(0,0,0,0.8), 0 0 0 1px rgba(212, 255, 0, 0.25);
	}

	.device-camera-notch {
		width: 60px;
		height: 14px;
		background: #000;
		position: absolute;
		top: 10px;
		left: 50%;
		transform: translateX(-50%);
		border-radius: 10px;
		z-index: 20;
	}

	.short-screen {
		width: 100%;
		height: 100%;
		background: #000;
		border-radius: 20px;
		overflow: hidden;
		position: relative;
	}

	.short-video-stage {
		width: 100%;
		height: 100%;
		position: relative;
		background: radial-gradient(circle at 50% 30%, #1f1f2e 0%, #0a0a0f 75%);
		display: flex;
		flex-direction: column;
		justify-content: flex-end;
		padding: 1.25rem 0.85rem;
	}

	.screen-flare {
		position: absolute;
		top: 15%;
		left: 50%;
		transform: translateX(-50%);
		width: 180px;
		height: 180px;
		background: radial-gradient(circle, rgba(212, 255, 0, 0.18) 0%, transparent 60%);
		pointer-events: none;
	}

	.short-speaker {
		position: absolute;
		top: 24%;
		left: 50%;
		transform: translateX(-50%);
		display: flex;
		flex-direction: column;
		align-items: center;
	}

	.short-speaker-head {
		width: 58px;
		height: 68px;
		background: #2e2e3c;
		border-radius: 28px 28px 24px 24px;
		border: 1px solid rgba(255, 255, 255, 0.15);
		box-shadow: 0 4px 12px rgba(0,0,0,0.5);
	}

	.short-speaker-torso {
		width: 110px;
		height: 80px;
		background: #20202c;
		border-radius: 36px 36px 0 0;
		margin-top: -6px;
	}

	.viral-score-floating {
		position: absolute;
		top: 2rem;
		left: 0.85rem;
		display: flex;
		align-items: center;
		gap: 0.35rem;
		background: rgba(0, 0, 0, 0.75);
		backdrop-filter: blur(8px);
		border: 1px solid var(--color-lime-border);
		color: var(--color-lime);
		font-family: var(--font-mono);
		font-size: 0.625rem;
		font-weight: 700;
		padding: 4px 8px;
		border-radius: var(--radius-xs);
		box-shadow: 0 4px 12px rgba(0,0,0,0.6);
	}

	:global(.fire-icon) {
		color: var(--color-lime);
	}

	.kinetic-captions-box {
		position: relative;
		z-index: 5;
		margin-bottom: 1.5rem;
		text-align: center;
	}

	.caption-line {
		display: flex;
		flex-wrap: wrap;
		justify-content: center;
		gap: 0.3rem 0.45rem;
	}

	.caption-word {
		font-family: var(--font-display);
		font-size: 1.25rem;
		font-weight: 800;
		line-height: 1.1;
		color: #ffffff;
		text-transform: uppercase;
		text-shadow: 0 2px 6px rgba(0,0,0,0.9);
		transition: all 0.15s ease-out;
		padding: 0 2px;
	}

	.caption-word.active {
		color: var(--color-lime);
		transform: scale(1.18);
		text-shadow: 0 0 16px var(--color-lime-glow-strong);
	}

	.caption-word.highlight {
		text-decoration: underline;
		text-decoration-color: var(--color-lime);
		text-underline-offset: 3px;
	}

	.audio-sync-tag {
		display: inline-block;
		margin-top: 0.4rem;
		font-family: var(--font-mono);
		font-size: 0.5rem;
		color: var(--text-dim);
		letter-spacing: 0.05em;
	}

	.social-side-actions {
		position: absolute;
		right: 0.6rem;
		bottom: 3.5rem;
		display: flex;
		flex-direction: column;
		gap: 0.65rem;
	}

	.side-pill {
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 2px;
		font-family: var(--font-mono);
		font-size: 0.5rem;
		color: var(--text-secondary);
	}

	.pill-dot {
		width: 18px;
		height: 18px;
		border-radius: 50%;
		background: rgba(255, 255, 255, 0.15);
		border: 1px solid rgba(255, 255, 255, 0.2);
	}

	.short-progress-bar {
		position: absolute;
		bottom: 0;
		left: 0;
		right: 0;
		height: 3px;
		background: rgba(255, 255, 255, 0.2);
	}

	.bar-fill {
		height: 100%;
		background: var(--color-lime);
		box-shadow: 0 0 8px var(--color-lime);
	}

	/* Asymmetric Clip Selector Panel (Right side floating) */
	.clip-selector-panel {
		position: absolute;
		right: 1.5rem;
		top: 2rem;
		width: 290px;
		background: rgba(14, 14, 20, 0.92);
		backdrop-filter: blur(16px);
		border: 1px solid var(--border-medium);
		border-radius: var(--radius-xs);
		padding: 1rem;
		z-index: 15;
		box-shadow: 0 16px 40px rgba(0, 0, 0, 0.6);
	}

	@media (max-width: 900px) {
		.clip-selector-panel {
			display: none;
		}
	}

	.panel-header {
		display: flex;
		justify-content: space-between;
		align-items: center;
		padding-bottom: 0.65rem;
		border-bottom: 1px solid var(--border-subtle);
		margin-bottom: 0.75rem;
	}

	.badge-count {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		background: var(--color-lime-dim);
		color: var(--color-lime);
		border: 1px solid var(--color-lime-border);
		padding: 1px 5px;
	}

	.detected-clips-list {
		display: flex;
		flex-direction: column;
		gap: 0.5rem;
	}

	.clip-item {
		display: flex;
		align-items: center;
		gap: 0.65rem;
		padding: 0.65rem 0.5rem;
		background: rgba(0, 0, 0, 0.4);
		border: 1px solid var(--border-subtle);
		border-radius: var(--radius-xs);
		transition: all var(--duration-fast) var(--ease-editorial);
	}

	.clip-item.selected {
		border-color: var(--color-lime);
		background: rgba(212, 255, 0, 0.04);
	}

	.clip-index {
		font-family: var(--font-mono);
		font-size: 0.75rem;
		font-weight: 700;
		color: var(--text-dim);
	}

	.clip-item.selected .clip-index {
		color: var(--color-lime);
	}

	.clip-meta {
		flex: 1;
	}

	.clip-title {
		font-family: var(--font-sans);
		font-size: 0.75rem;
		font-weight: 600;
		color: var(--text-primary);
		line-height: 1.25;
		margin-bottom: 2px;
	}

	.clip-stats {
		display: flex;
		justify-content: space-between;
		font-family: var(--font-mono);
		font-size: 0.5625rem;
	}

	.clip-stats .time {
		color: var(--text-muted);
	}

	.retention-score {
		color: var(--color-lime);
		font-weight: 600;
	}

	.retention-score.dim {
		color: var(--text-muted);
	}

	.status-indicator {
		width: 6px;
		height: 6px;
		border-radius: 50%;
		background: #2a2a36;
	}

	.status-indicator.active {
		background: var(--color-lime);
		box-shadow: 0 0 6px var(--color-lime);
	}

	/* Bottom Timeline Strip */
	.composition-timeline-strip {
		background: #09090d;
		border-top: 1px solid var(--border-subtle);
		padding: 0.75rem 1.25rem;
		display: flex;
		flex-direction: column;
		gap: 0.65rem;
	}

	.timeline-controls {
		display: flex;
		align-items: center;
		gap: 1rem;
		font-family: var(--font-mono);
	}

	.play-toggle {
		width: 28px;
		height: 28px;
		background: var(--bg-surface);
		border: 1px solid var(--border-subtle);
		color: var(--text-primary);
		border-radius: var(--radius-xs);
		display: flex;
		align-items: center;
		justify-content: center;
		cursor: pointer;
		transition: border-color 0.15s ease;
	}

	.play-toggle:hover {
		border-color: var(--color-lime);
	}

	.pause-bars {
		display: inline-flex;
		gap: 3px;
	}

	.pause-bars::before, .pause-bars::after {
		content: '';
		width: 2px;
		height: 10px;
		background: var(--color-lime);
	}

	.timeline-timecode {
		font-size: 0.75rem;
		display: flex;
		gap: 0.35rem;
	}

	.active-tc {
		color: var(--text-primary);
		font-weight: 600;
	}

	.total-tc {
		color: var(--text-dim);
	}

	.hook-alert {
		margin-left: auto;
		display: flex;
		align-items: center;
		gap: 0.35rem;
		font-size: 0.625rem;
		color: var(--color-lime);
		background: var(--color-lime-dim);
		padding: 3px 8px;
		border: 1px solid var(--color-lime-border);
		border-radius: var(--radius-xs);
	}

	:global(.zap-icon) {
		color: var(--color-lime);
	}

	@media (max-width: 640px) {
		.hook-alert {
			display: none;
		}
	}
</style>
