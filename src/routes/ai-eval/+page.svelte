<script lang="ts">
	import { onMount } from 'svelte';
	import {
		fetchBlindPairs,
		submitBlindReview,
		submitBRollHumanReview,
		fetchEvalAnalytics,
		type BlindPair
	} from '$lib/api/aiEvalClient';

	let activeTab: 'highlight' | 'broll' | 'analytics' = 'highlight';
	let pairs: BlindPair[] = [];
	let currentIndex = 0;
	let reviewerId = 'reviewer_1';
	let consentVerified = true;
	let statusMessage = '';
	let errorMessage = '';
	let analytics: any = null;

	// Blind highlight review state
	let preference: 'clip_a' | 'clip_b' | 'equally_good' | 'neither' = 'equally_good';
	let engagementA = 3;
	let engagementB = 3;
	let contextA = 3;
	let contextB = 3;
	let boundaryA = 3;
	let boundaryB = 3;
	let redundancyA = 3;
	let redundancyB = 3;
	let notes = '';

	// B-roll human review state
	let brollSourceVideoId = '';
	let brollTranscript = '';
	let brollClipId = '';
	let brollDescription = '';
	let brollRating: 'positive' | 'borderline' | 'negative' = 'positive';
	let brollCategory = 'general';

	$: currentPair = pairs[currentIndex] ?? null;

	onMount(async () => {
		try {
			pairs = await fetchBlindPairs();
		} catch (e: any) {
			errorMessage = e?.message ?? 'Backend unavailable';
		}
	});

	async function handleSubmitBlind() {
		if (!currentPair) return;
		errorMessage = '';
		statusMessage = '';
		try {
			await submitBlindReview({
				pair_id: currentPair.pair_id,
				preference,
				engagement_a: engagementA,
				engagement_b: engagementB,
				context_a: contextA,
				context_b: contextB,
				boundary_a: boundaryA,
				boundary_b: boundaryB,
				redundancy_a: redundancyA,
				redundancy_b: redundancyB,
				notes,
				user_consent_verified: consentVerified,
				consent_asset_id: currentPair.asset_id
			});
			statusMessage = 'Review saved to persistent database (timelines untouched).';
			if (currentIndex + 1 < pairs.length) currentIndex += 1;
		} catch (e: any) {
			errorMessage = e?.message ?? 'Submit failed';
		}
	}

	async function handleSubmitBRoll() {
		errorMessage = '';
		statusMessage = '';
		try {
			await submitBRollHumanReview({
				source_video_id: brollSourceVideoId,
				transcript_segment: brollTranscript,
				candidate_clip_id: brollClipId,
				candidate_description: brollDescription,
				relevance_rating: brollRating,
				category: brollCategory,
				content_type: 'video'
			});
			statusMessage = 'Human B-roll judgement saved (provenance: human_reviewed).';
		} catch (e: any) {
			errorMessage = e?.message ?? 'Submit failed';
		}
	}

	async function loadAnalytics() {
		activeTab = 'analytics';
		try {
			analytics = await fetchEvalAnalytics();
		} catch (e: any) {
			errorMessage = e?.message ?? 'Analytics load failed';
		}
	}
</script>

<div class="min-h-screen bg-slate-950 text-slate-100 p-6 max-w-6xl mx-auto">
	<header class="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800 pb-4 mb-6">
		<div>
			<h1 class="text-2xl font-bold">FRAMORA AI — Blind Human Evaluation</h1>
			<p class="text-sm text-slate-400">
				Shadow-mode comparison only. Original uploads remain immutable; production timelines are never mutated.
			</p>
		</div>
		<div class="flex items-center gap-2">
			<label class="text-xs text-slate-400" for="revId">Reviewer:</label>
			<input id="revId" bind:value={reviewerId} class="bg-slate-900 border border-slate-700 rounded px-2 py-1 text-sm" />
		</div>
	</header>

	<nav class="flex gap-2 mb-6">
		<button class="px-4 py-2 rounded text-sm font-medium {activeTab === 'highlight' ? 'bg-indigo-600' : 'bg-slate-900'}" on:click={() => (activeTab = 'highlight')}>
			Blind Highlight A/B
		</button>
		<button class="px-4 py-2 rounded text-sm font-medium {activeTab === 'broll' ? 'bg-indigo-600' : 'bg-slate-900'}" on:click={() => (activeTab = 'broll')}>
			B-Roll Human Relevance
		</button>
		<button class="px-4 py-2 rounded text-sm font-medium {activeTab === 'analytics' ? 'bg-indigo-600' : 'bg-slate-900'}" on:click={loadAnalytics}>
			Evaluation Analytics
		</button>
	</nav>

	{#if statusMessage}
		<div class="mb-4 p-3 rounded bg-emerald-950 border border-emerald-700 text-emerald-200 text-sm">{statusMessage}</div>
	{/if}
	{#if errorMessage}
		<div class="mb-4 p-3 rounded bg-rose-950 border border-rose-700 text-rose-200 text-sm">{errorMessage}</div>
	{/if}

	{#if activeTab === 'highlight'}
		{#if currentPair}
			<div class="space-y-6">
				<div class="text-xs text-slate-400">
					Pair {currentIndex + 1} / {pairs.length} • Source Video: <span class="font-mono">{currentPair.source_video_id}</span> • Category: {currentPair.category}
				</div>

				<div class="grid grid-cols-1 md:grid-cols-2 gap-6">
					<div class="bg-slate-900 border border-slate-800 rounded-lg p-4 space-y-3">
						<h2 class="font-semibold text-lg">Candidate Clip A (Anonymized)</h2>
						<p class="text-xs text-slate-400">Window: {currentPair.clip_a.start_sec}s – {currentPair.clip_a.end_sec}s ({currentPair.clip_a.duration_sec}s)</p>
						{#if currentPair.clip_a.video_url}
							<video controls class="w-full rounded bg-black" src={currentPair.clip_a.video_url}></video>
						{:else}
							<div class="h-36 flex items-center justify-center bg-slate-950 rounded text-xs text-slate-500">Preview window {currentPair.clip_a.start_sec}s – {currentPair.clip_a.end_sec}s</div>
						{/if}
						<div class="grid grid-cols-2 gap-2 text-xs">
							<label>Engagement (1-5): <input type="number" min="1" max="5" bind:value={engagementA} class="w-16 bg-slate-950 border border-slate-700 rounded px-2 py-1" /></label>
							<label>Context (1-5): <input type="number" min="1" max="5" bind:value={contextA} class="w-16 bg-slate-950 border border-slate-700 rounded px-2 py-1" /></label>
							<label>Boundaries (1-5): <input type="number" min="1" max="5" bind:value={boundaryA} class="w-16 bg-slate-950 border border-slate-700 rounded px-2 py-1" /></label>
							<label>Redundancy (1-5): <input type="number" min="1" max="5" bind:value={redundancyA} class="w-16 bg-slate-950 border border-slate-700 rounded px-2 py-1" /></label>
						</div>
					</div>

					<div class="bg-slate-900 border border-slate-800 rounded-lg p-4 space-y-3">
						<h2 class="font-semibold text-lg">Candidate Clip B (Anonymized)</h2>
						<p class="text-xs text-slate-400">Window: {currentPair.clip_b.start_sec}s – {currentPair.clip_b.end_sec}s ({currentPair.clip_b.duration_sec}s)</p>
						{#if currentPair.clip_b.video_url}
							<video controls class="w-full rounded bg-black" src={currentPair.clip_b.video_url}></video>
						{:else}
							<div class="h-36 flex items-center justify-center bg-slate-950 rounded text-xs text-slate-500">Preview window {currentPair.clip_b.start_sec}s – {currentPair.clip_b.end_sec}s</div>
						{/if}
						<div class="grid grid-cols-2 gap-2 text-xs">
							<label>Engagement (1-5): <input type="number" min="1" max="5" bind:value={engagementB} class="w-16 bg-slate-950 border border-slate-700 rounded px-2 py-1" /></label>
							<label>Context (1-5): <input type="number" min="1" max="5" bind:value={contextB} class="w-16 bg-slate-950 border border-slate-700 rounded px-2 py-1" /></label>
							<label>Boundaries (1-5): <input type="number" min="1" max="5" bind:value={boundaryB} class="w-16 bg-slate-950 border border-slate-700 rounded px-2 py-1" /></label>
							<label>Redundancy (1-5): <input type="number" min="1" max="5" bind:value={redundancyB} class="w-16 bg-slate-950 border border-slate-700 rounded px-2 py-1" /></label>
						</div>
					</div>
				</div>

				<div class="bg-slate-900 border border-slate-800 rounded-lg p-4 space-y-4">
					<div class="flex flex-wrap gap-4 text-sm">
						<label><input type="radio" bind:group={preference} value="clip_a" /> Clip A is better</label>
						<label><input type="radio" bind:group={preference} value="clip_b" /> Clip B is better</label>
						<label><input type="radio" bind:group={preference} value="equally_good" /> Equally good</label>
						<label><input type="radio" bind:group={preference} value="neither" /> Neither is useful</label>
					</div>
					<textarea bind:value={notes} placeholder="Optional reviewer notes..." class="w-full bg-slate-950 border border-slate-700 rounded p-2 text-sm"></textarea>
					<label class="flex items-center gap-2 text-xs text-slate-300">
						<input type="checkbox" bind:checked={consentVerified} /> User consent verified for evaluation
					</label>
					<button on:click={handleSubmitBlind} class="px-5 py-2 bg-indigo-600 hover:bg-indigo-500 rounded text-sm font-semibold">
						Submit Blind Review
					</button>
				</div>
			</div>
		{:else}
			<p class="text-sm text-slate-400">No blind pairs generated yet. Call <code class="text-slate-200">POST /api/v2/ai/eval/blind-pairs/generate</code> for an uploaded asset.</p>
		{/if}
	{:else if activeTab === 'broll'}
		<div class="bg-slate-900 border border-slate-800 rounded-lg p-5 space-y-4 max-w-2xl">
			<h2 class="font-semibold text-lg">Human B-Roll Relevance Judgement</h2>
			<input bind:value={brollSourceVideoId} placeholder="Source Video ID" class="w-full bg-slate-950 border border-slate-700 rounded px-3 py-2 text-sm" />
			<textarea bind:value={brollTranscript} placeholder="Spoken transcript segment..." class="w-full bg-slate-950 border border-slate-700 rounded px-3 py-2 text-sm"></textarea>
			<input bind:value={brollClipId} placeholder="Candidate B-Roll Clip ID" class="w-full bg-slate-950 border border-slate-700 rounded px-3 py-2 text-sm" />
			<input bind:value={brollDescription} placeholder="Candidate B-Roll Description" class="w-full bg-slate-950 border border-slate-700 rounded px-3 py-2 text-sm" />
			<div class="flex gap-4 text-sm">
				<label><input type="radio" bind:group={brollRating} value="positive" /> Positive</label>
				<label><input type="radio" bind:group={brollRating} value="borderline" /> Borderline</label>
				<label><input type="radio" bind:group={brollRating} value="negative" /> Negative</label>
			</div>
			<button on:click={handleSubmitBRoll} class="px-5 py-2 bg-indigo-600 hover:bg-indigo-500 rounded text-sm font-semibold">
				Save Human Judgement
			</button>
		</div>
	{:else if activeTab === 'analytics'}
		<div class="bg-slate-900 border border-slate-800 rounded-lg p-5">
			<h2 class="font-semibold text-lg mb-3">Human Evaluation Analytics (Clustered by Source Video)</h2>
			{#if analytics}
				<pre class="text-xs bg-slate-950 p-4 rounded overflow-x-auto">{JSON.stringify(analytics, null, 2)}</pre>
			{/if}
		</div>
	{/if}
</div>
