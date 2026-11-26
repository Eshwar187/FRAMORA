<script lang="ts">
	import '../lib/styles/theme.css';
	import { onMount } from 'svelte';
	import { page } from '$app/state';
	import { goto } from '$app/navigation';
	import GrainOverlay from '$lib/components/GrainOverlay.svelte';
	import LoadingScreen from '$lib/components/LoadingScreen.svelte';
	import HardwareModal from '$lib/components/system/HardwareModal.svelte';
	import { auth } from '$lib/stores/authStore.svelte';

	let { children } = $props();

	const PROTECTED_PREFIXES = ['/editor', '/workspace', '/review', '/captions', '/export', '/exports', '/ingest', '/media', '/settings', '/admin'];

	onMount(() => {
		auth.init();
	});

	$effect(() => {
		if (auth.isInitialized && !auth.isAuthenticated) {
			const pathname = page.url.pathname;
			const isProtected = PROTECTED_PREFIXES.some(
				(p) => pathname === p || pathname.startsWith(`${p}/`)
			);
			if (isProtected) {
				const redirectTarget = encodeURIComponent(pathname + page.url.search);
				goto(`/login?redirect=${redirectTarget}`);
			}
		}
	});
</script>

<LoadingScreen />
<GrainOverlay />
<HardwareModal />
{@render children()}
