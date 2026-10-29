<script lang="ts">
	import Navigation from '$lib/components/Navigation.svelte';
	import HeroSection from '$lib/components/HeroSection.svelte';
	import CoreCapabilities from '$lib/components/CoreCapabilities.svelte';
	import InteractiveStudioDemo from '$lib/components/InteractiveStudioDemo.svelte';
	import AsymmetricFeatures from '$lib/components/AsymmetricFeatures.svelte';
	import TechnicalSpecs from '$lib/components/TechnicalSpecs.svelte';
	import CallToAction from '$lib/components/CallToAction.svelte';
	import Footer from '$lib/components/Footer.svelte';
	import { BRAND } from '$lib/config/brand';
</script>

<svelte:head>
	<title>{BRAND.name} — TURN LONG VIDEOS INTO VIRAL SHORTS</title>
	<meta name="description" content="FRAMORA is an art-directed AI video creation and editing studio. Automated speaker isolation, semantic punch-in cropping, kinetic typography, and multi-platform vertical shorts mastering." />
</svelte:head>

<div class="landing-page">
	<Navigation />

	<main id="main-content">
		<HeroSection />
		<CoreCapabilities />
		<InteractiveStudioDemo />
		<AsymmetricFeatures />
		<TechnicalSpecs />
		<CallToAction />
	</main>

	<Footer />
</div>

<style>
	.landing-page {
		width: 100%;
		min-height: 100vh;
		background-color: var(--bg-void);
		position: relative;
	}

	main {
		display: flex;
		flex-direction: column;
		width: 100%;
	}
</style>
