<script lang="ts">
	import '../lib/styles/theme.css';
	import GrainOverlay from '$lib/components/GrainOverlay.svelte';
	import LoadingScreen from '$lib/components/LoadingScreen.svelte';

	let { children } = $props();
</script>

<LoadingScreen />
<GrainOverlay />
{@render children()}
