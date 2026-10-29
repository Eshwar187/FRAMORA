<script lang="ts">
	import { BRAND } from '$lib/config/brand';

	interface Props {
		size?: 'sm' | 'md' | 'lg' | 'xl';
		showWordmark?: boolean;
		showTagline?: boolean;
		interactive?: boolean;
		monochrome?: boolean;
	}

	let {
		size = 'md',
		showWordmark = true,
		showTagline = false,
		interactive = false,
		monochrome = false
	}: Props = $props();
</script>

<div
	class="framora-logo-container size-{size}"
	class:interactive
	class:monochrome
>
	<!-- Classic Optical & Film Aperture Monogram -->
	<div class="logo-mark" aria-hidden="true">
		<svg
			viewBox="0 0 100 100"
			class="mark-svg"
			fill="none"
			xmlns="http://www.w3.org/2000/svg"
		>
			<!-- Outer 35mm Film Frame Boundary -->
			<rect
				x="6"
				y="6"
				width="88"
				height="88"
				rx="3"
				stroke="currentColor"
				stroke-width="3"
				stroke-opacity="0.8"
			/>

			<!-- Optical Alignment Registration Notches -->
			<path d="M50 2 V10 M50 90 V98 M2 50 H10 M90 50 H98" stroke="currentColor" stroke-width="2" stroke-opacity="0.5" />

			<!-- 35mm Sprocket Hole Perforations (Left & Right) -->
			<rect x="9" y="18" width="6" height="8" rx="1" fill="currentColor" fill-opacity="0.3" />
			<rect x="9" y="46" width="6" height="8" rx="1" fill="currentColor" fill-opacity="0.3" />
			<rect x="9" y="74" width="6" height="8" rx="1" fill="currentColor" fill-opacity="0.3" />
			<rect x="85" y="18" width="6" height="8" rx="1" fill="currentColor" fill-opacity="0.3" />
			<rect x="85" y="46" width="6" height="8" rx="1" fill="currentColor" fill-opacity="0.3" />
			<rect x="85" y="74" width="6" height="8" rx="1" fill="currentColor" fill-opacity="0.3" />

			<!-- Inner Classic Interlocking 'F' Monogram -->
			<!-- Vertical Stem -->
			<path
				d="M28 24 H40 V76 H28 Z"
				fill="currentColor"
			/>
			<!-- Top Crossbar with Angled Finial -->
			<path
				d="M38 24 H74 L68 36 H38 Z"
				fill="currentColor"
			/>
			<!-- Center Crossbar with Aperture Notch -->
			<path
				d="M38 45 H62 L56 57 H38 Z"
				fill="currentColor"
			/>

			<!-- Anamorphic Prism Aperture Triangle (Right Side Accent) -->
			<path
				d="M74 38 L82 50 L74 62 Z"
				fill={monochrome ? 'currentColor' : 'var(--color-lime)'}
				class="prism-accent"
			/>

			<!-- Central Acid-Lime Optical Sensor Point -->
			<rect
				x="47"
				y="33"
				width="6"
				height="6"
				fill={monochrome ? 'currentColor' : 'var(--color-lime)'}
				class="sensor-core"
			/>
		</svg>
	</div>

	<!-- Classic Editorial Wordmark -->
	{#if showWordmark}
		<div class="wordmark-group">
			<span class="brand-text">{BRAND.name}</span>
			{#if showTagline}
				<span class="sub-label">CINEMATIC AI STUDIO</span>
			{/if}
		</div>
	{/if}
</div>

<style>
	.framora-logo-container {
		display: inline-flex;
		align-items: center;
		gap: 0.75rem;
		color: var(--text-primary);
		text-decoration: none;
		user-select: none;
	}

	.logo-mark {
		position: relative;
		display: flex;
		align-items: center;
		justify-content: center;
		color: var(--text-primary);
		transition: transform 0.25s cubic-bezier(0.16, 1, 0.3, 1), filter 0.25s ease;
	}

	.mark-svg {
		width: 100%;
		height: 100%;
		display: block;
	}

	.sensor-core {
		box-shadow: 0 0 10px var(--color-lime);
	}

	.prism-accent {
		transition: transform 0.2s ease, opacity 0.2s ease;
	}

	/* Sizes */
	.size-sm .logo-mark {
		width: 24px;
		height: 24px;
	}
	.size-sm .brand-text {
		font-size: 1.25rem;
		letter-spacing: 0.12em;
	}

	.size-md .logo-mark {
		width: 32px;
		height: 32px;
	}
	.size-md .brand-text {
		font-size: 1.65rem;
		letter-spacing: 0.14em;
	}

	.size-lg .logo-mark {
		width: 48px;
		height: 48px;
	}
	.size-lg .brand-text {
		font-size: 2.35rem;
		letter-spacing: 0.16em;
	}

	.size-xl .logo-mark {
		width: 72px;
		height: 72px;
	}
	.size-xl .brand-text {
		font-size: 3.5rem;
		letter-spacing: 0.2em;
	}

	.wordmark-group {
		display: flex;
		flex-direction: column;
		line-height: 1;
	}

	.brand-text {
		font-family: var(--font-display);
		font-weight: 900;
		text-transform: uppercase;
		color: var(--text-primary);
		line-height: 0.95;
	}

	.sub-label {
		font-family: var(--font-mono);
		font-size: 0.5rem;
		letter-spacing: 0.22em;
		color: var(--color-lime);
		text-transform: uppercase;
		margin-top: 4px;
	}

	/* Interactive state */
	.interactive:hover .logo-mark {
		transform: scale(1.05);
		filter: drop-shadow(0 0 12px var(--color-lime-glow));
	}

	.interactive:hover .prism-accent {
		transform: translateX(2px);
	}
</style>
