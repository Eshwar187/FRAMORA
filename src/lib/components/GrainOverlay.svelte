<script lang="ts">
	// High-performance subtle analog film-grain texture
</script>

<div class="grain-container" aria-hidden="true">
	<svg class="grain-svg" xmlns="http://www.w3.org/2000/svg">
		<filter id="cutflow-grain-filter">
			<feTurbulence
				type="fractalNoise"
				baseFrequency="0.8"
				numOctaves="3"
				stitchTiles="stitch"
			/>
			<feColorMatrix type="saturate" values="0" />
		</filter>
		<rect width="100%" height="100%" filter="url(#cutflow-grain-filter)" />
	</svg>
</div>

<style>
	.grain-container {
		position: fixed;
		top: 0;
		left: 0;
		width: 100vw;
		height: 100vh;
		pointer-events: none;
		z-index: 9999;
		overflow: hidden;
		opacity: 0.045;
		mix-blend-mode: screen;
	}

	.grain-svg {
		width: 100%;
		height: 100%;
		display: block;
	}

	@media (prefers-reduced-motion: reduce) {
		.grain-container {
			opacity: 0.03;
		}
	}
</style>
