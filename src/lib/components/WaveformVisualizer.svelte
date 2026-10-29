<script lang="ts">
	interface Props {
		waveform?: number[];
		isPlaying?: boolean;
		interactive?: boolean;
		activePercent?: number;
		height?: number;
		onseek?: (percent: number) => void;
	}

	let {
		waveform = [18, 32, 54, 76, 92, 100, 84, 62, 45, 78, 95, 88, 60, 42, 65, 85, 90, 72, 55, 38, 70, 94, 82, 50, 28, 64, 86, 90, 75, 48, 30, 58, 88, 92, 68, 40, 62, 85, 78, 35],
		isPlaying = false,
		interactive = true,
		activePercent = 38,
		height = 54,
		onseek
	}: Props = $props();

	function handleBarClick(index: number) {
		if (!interactive || !onseek) return;
		const pct = (index / (waveform.length - 1)) * 100;
		onseek(pct);
	}
</script>

<div class="waveform-box" style="--waveform-height: {height}px;">
	<div class="db-meter" aria-hidden="true">
		<span class="db-marker">-0dB</span>
		<span class="db-marker">-6dB</span>
		<span class="db-marker">-18dB</span>
	</div>

	<div class="bars-container" role="slider" aria-label="Audio waveform scrubber" aria-valuenow={Math.round(activePercent)}>
		{#each waveform as val, i}
			{@const barPct = (i / (waveform.length - 1)) * 100}
			{@const isPlayed = barPct <= activePercent}
			{@const isLead = Math.abs(barPct - activePercent) < 3.5}
			<button
				type="button"
				class="waveform-bar"
				class:played={isPlayed}
				class:lead={isLead}
				class:animated={isPlaying}
				style="--bar-val: {val}%; --bar-delay: {i * 18}ms;"
				onclick={() => handleBarClick(i)}
				aria-label={`Seek to ${Math.round(barPct)}%`}
			>
				<span class="bar-fill"></span>
			</button>
		{/each}

		<!-- Active playhead line -->
		<div class="playhead" style="left: {activePercent}%">
			<span class="playhead-needle"></span>
			<span class="playhead-tag">{Math.round(activePercent)}%</span>
		</div>
	</div>

	<div class="freq-meter" aria-hidden="true">
		<span class="freq-label">40Hz</span>
		<span class="freq-label">1kHz</span>
		<span class="freq-label">16kHz</span>
	</div>
</div>

<style>
	.waveform-box {
		width: 100%;
		display: flex;
		align-items: center;
		gap: 0.6rem;
		padding: 0.5rem 0.75rem;
		background: rgba(0, 0, 0, 0.45);
		border: 1px solid var(--border-subtle);
		border-radius: var(--radius-xs);
		user-select: none;
	}

	.db-meter, .freq-meter {
		display: flex;
		flex-direction: column;
		justify-content: space-between;
		height: var(--waveform-height);
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		color: var(--text-dim);
		line-height: 1;
		pointer-events: none;
	}

	.freq-meter {
		text-align: right;
	}

	.bars-container {
		flex: 1;
		height: var(--waveform-height);
		display: flex;
		align-items: center;
		gap: 2.5px;
		position: relative;
		cursor: pointer;
	}

	.waveform-bar {
		flex: 1;
		height: 100%;
		display: flex;
		align-items: center;
		justify-content: center;
		background: transparent;
		border: none;
		padding: 0;
		cursor: pointer;
		position: relative;
	}

	.bar-fill {
		width: 100%;
		height: var(--bar-val);
		min-height: 4px;
		background: #2a2a34;
		border-radius: 1px;
		transition: height var(--duration-fast) var(--ease-editorial),
					background-color var(--duration-fast) var(--ease-editorial);
	}

	.waveform-bar:hover .bar-fill {
		background: var(--text-secondary);
	}

	.waveform-bar.played .bar-fill {
		background: var(--color-lime);
		box-shadow: 0 0 6px var(--color-lime-glow);
	}

	.waveform-bar.lead .bar-fill {
		background: #ffffff;
		box-shadow: 0 0 10px #ffffff;
	}

	.waveform-bar.animated .bar-fill {
		animation: pulse-bar 1.2s infinite ease-in-out alternate;
		animation-delay: var(--bar-delay);
	}

	@keyframes pulse-bar {
		0% { transform: scaleY(0.85); }
		100% { transform: scaleY(1.15); }
	}

	.playhead {
		position: absolute;
		top: 0;
		bottom: 0;
		width: 1px;
		pointer-events: none;
		z-index: 5;
		transform: translateX(-50%);
		transition: left 0.1s linear;
	}

	.playhead-needle {
		display: block;
		width: 1px;
		height: 100%;
		background: var(--color-lime);
		box-shadow: 0 0 8px var(--color-lime);
	}

	.playhead-tag {
		position: absolute;
		top: -14px;
		left: 50%;
		transform: translateX(-50%);
		font-family: var(--font-mono);
		font-size: 0.5rem;
		background: var(--color-lime);
		color: var(--color-lime-text);
		padding: 1px 3px;
		border-radius: 1px;
		font-weight: 700;
	}

	@media (prefers-reduced-motion: reduce) {
		.waveform-bar.animated .bar-fill {
			animation: none;
		}
	}
</style>
