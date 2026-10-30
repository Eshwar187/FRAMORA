<script lang="ts">
	import { AlertTriangle, CheckCircle2, Shield } from 'lucide-svelte';

	interface Props {
		captionPositionY: number; // in %
	}

	let { captionPositionY }: Props = $props();

	// Check if current Y is within safe bounds (between 16% and 80%)
	const isPositionSafe = $derived(captionPositionY >= 16 && captionPositionY <= 80);
	const statusMessage = $derived.by(() => {
		if (captionPositionY < 16) {
			return 'Top UI Hazard: Header controls and search bar may obscure text.';
		}
		if (captionPositionY > 80) {
			return 'Bottom UI Hazard: Description, hashtags, and sound ticker will overlap.';
		}
		return 'Optimal Placement: Within 9:16 vertical safe margins.';
	});
</script>

<div class="safe-zones-container" aria-hidden="true">
	<!-- Top App Header Exclusion Zone (0% - 15%) -->
	<div class="hazard-zone zone-top">
		<div class="zone-badge">
			<Shield size={10} />
			<span>Top Clearance Area (Avoid below 16%)</span>
		</div>
	</div>

	<!-- Right Social Engagement Actions Exclusion Gutter (35% - 82%) -->
	<div class="hazard-zone zone-right">
		<div class="action-slot">Like</div>
		<div class="action-slot">Comment</div>
		<div class="action-slot">Share</div>
		<div class="action-slot">Sound</div>
	</div>

	<!-- Bottom Metadata & Sound Bar Exclusion Zone (82% - 100%) -->
	<div class="hazard-zone zone-bottom">
		<div class="zone-badge">
			<Shield size={10} />
			<span>Social Title & Sound Ticker Zone (Avoid above 80%)</span>
		</div>
	</div>

	<!-- Live Caption Placement Line Indicator -->
	<div
		class="caption-anchor-line"
		class:hazard={!isPositionSafe}
		style="top: {captionPositionY}%;"
	>
		<div class="anchor-label">
			{#if isPositionSafe}
				<CheckCircle2 size={11} class="safe-icon" />
				<span>Safe Placement: {captionPositionY}%</span>
			{:else}
				<AlertTriangle size={11} class="alert-icon" />
				<span>{statusMessage}</span>
			{/if}
		</div>
	</div>
</div>

<style>
	.safe-zones-container {
		position: absolute;
		inset: 0;
		pointer-events: none;
		z-index: 8;
	}

	.hazard-zone {
		position: absolute;
		background: rgba(255, 60, 60, 0.06);
		border: 1px dashed rgba(255, 60, 60, 0.35);
		box-sizing: border-box;
	}

	.zone-top {
		top: 0;
		left: 0;
		right: 0;
		height: 15%;
		display: flex;
		align-items: flex-end;
		justify-content: center;
		padding-bottom: 4px;
	}

	.zone-right {
		top: 35%;
		right: 0;
		width: 58px;
		height: 46%;
		border-right: none;
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: space-around;
		padding: 4px;
	}

	.action-slot {
		font-family: var(--font-mono);
		font-size: 0.5rem;
		color: rgba(255, 255, 255, 0.4);
		background: rgba(0, 0, 0, 0.4);
		border-radius: 2px;
		padding: 2px 4px;
	}

	.zone-bottom {
		bottom: 0;
		left: 0;
		right: 0;
		height: 18%;
		display: flex;
		align-items: flex-start;
		justify-content: center;
		padding-top: 4px;
	}

	.zone-badge {
		background: rgba(0, 0, 0, 0.7);
		border: 1px solid rgba(255, 60, 60, 0.4);
		color: #ff8888;
		font-family: var(--font-mono);
		font-size: 0.5rem;
		font-weight: 700;
		padding: 1px 6px;
		border-radius: 3px;
		display: inline-flex;
		align-items: center;
		gap: 3px;
	}

	/* Anchor line indicating caption Y position */
	.caption-anchor-line {
		position: absolute;
		left: 4%;
		right: 4%;
		height: 1px;
		background: rgba(212, 255, 0, 0.4);
		display: flex;
		align-items: center;
		justify-content: center;
		transition: top 0.15s ease-out;
	}

	.caption-anchor-line.hazard {
		background: rgba(255, 68, 68, 0.6);
	}

	.anchor-label {
		background: #09090f;
		border: 1px solid var(--color-lime);
		color: var(--color-lime);
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		font-weight: 700;
		padding: 2px 8px;
		border-radius: 3px;
		display: inline-flex;
		align-items: center;
		gap: 4px;
		box-shadow: 0 2px 8px rgba(0, 0, 0, 0.8);
	}

	.caption-anchor-line.hazard .anchor-label {
		border-color: #ff4444;
		color: #ff6666;
	}

	:global(.safe-icon) {
		color: var(--color-lime);
	}

	:global(.alert-icon) {
		color: #ff4444;
	}
</style>
