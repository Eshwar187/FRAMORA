<script lang="ts">
	import { editor } from '$lib/stores/editorStore.svelte';
	import { formatTimecode } from '$lib/utils/audioWaveform';
	import { onMount } from 'svelte';

	let activeTab = $state<'scenes' | 'search' | 'status'>('scenes');
	let searchQuery = $state<string>('');
	let searchDebounceTimer: any = null;

	onMount(() => {
		if (editor.isIntelligenceModalOpen) {
			editor.loadAnalysisData();
		}
	});

	function handleSearchInput(e: Event) {
		const target = e.target as HTMLInputElement;
		searchQuery = target.value;
		clearTimeout(searchDebounceTimer);
		searchDebounceTimer = setTimeout(() => {
			if (searchQuery.trim()) {
				editor.performIntelligenceSearch(searchQuery);
			} else {
				editor.sceneSearchResults = [];
				editor.transcriptSearchResults = [];
			}
		}, 300);
	}

	function handleSeek(seconds: number) {
		editor.seekToSourceTimestamp(seconds);
	}
</script>

{#if editor.isIntelligenceModalOpen}
	<!-- Modal Backdrop -->
	<div
		class="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-sm p-4 overflow-y-auto animate-fade-in"
		role="dialog"
		aria-modal="true"
		aria-labelledby="intelligence-modal-title"
	>
		<!-- Modal Container -->
		<div
			class="relative w-full max-w-4xl bg-[#0F0F12] border border-[#27272A] rounded-xl shadow-2xl overflow-hidden flex flex-col max-h-[90vh]"
		>
			<!-- Header -->
			<div class="flex items-center justify-between px-6 py-4 border-b border-[#1F1F23] bg-[#141418]">
				<div class="flex items-center gap-3">
					<div class="w-8 h-8 rounded-lg bg-[#CCFF00]/10 border border-[#CCFF00]/30 flex items-center justify-center text-[#CCFF00]">
						<svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
							<circle cx="12" cy="12" r="3"/>
							<path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"/>
						</svg>
					</div>
					<div>
						<h2 id="intelligence-modal-title" class="text-sm font-bold uppercase tracking-wider text-white flex items-center gap-2">
							Multimodal Media Intelligence
							<span class="text-[10px] font-mono px-2 py-0.5 rounded bg-[#27272A] text-[#A1A1AA]">PHASE 2E</span>
						</h2>
						<p class="text-xs text-[#71717A]">
							Scene boundary detection, visual understanding, and semantic transcript discovery
						</p>
					</div>
				</div>

				<!-- Navigation Tabs -->
				<div class="flex items-center gap-1 bg-[#18181B] p-1 rounded-lg border border-[#27272A]">
					<button
						type="button"
						onclick={() => (activeTab = 'scenes')}
						class="px-3 py-1 rounded text-xs font-mono transition-colors {activeTab === 'scenes' ? 'bg-[#27272A] text-[#CCFF00] font-bold' : 'text-[#A1A1AA] hover:text-white'}"
					>
						Scenes ({editor.analyzedScenes.length})
					</button>
					<button
						type="button"
						onclick={() => (activeTab = 'search')}
						class="px-3 py-1 rounded text-xs font-mono transition-colors {activeTab === 'search' ? 'bg-[#27272A] text-[#CCFF00] font-bold' : 'text-[#A1A1AA] hover:text-white'}"
					>
						Semantic Search
					</button>
					<button
						type="button"
						onclick={() => (activeTab = 'status')}
						class="px-3 py-1 rounded text-xs font-mono transition-colors {activeTab === 'status' ? 'bg-[#27272A] text-[#CCFF00] font-bold' : 'text-[#A1A1AA] hover:text-white'}"
					>
						Capabilities
					</button>
				</div>

				<button
					type="button"
					onclick={() => editor.closeIntelligenceModal()}
					class="p-1.5 rounded-lg text-[#71717A] hover:text-white hover:bg-[#27272A] transition-colors"
					aria-label="Close dialog"
				>
					<svg class="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
						<line x1="18" y1="6" x2="6" y2="18"></line>
						<line x1="6" y1="6" x2="18" y2="18"></line>
					</svg>
				</button>
			</div>

			<!-- Body -->
			<div class="p-6 overflow-y-auto flex-1 min-h-0 text-sm space-y-4">
				<!-- Tab 1: Visual Scenes Browser -->
				{#if activeTab === 'scenes'}
					{#if editor.isLoadingScenes}
						<div class="flex flex-col items-center justify-center py-12 text-[#71717A] font-mono text-xs gap-3">
							<svg class="animate-spin w-6 h-6 text-[#CCFF00]" viewBox="0 0 24 24" fill="none" stroke="currentColor">
								<circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
								<path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z"></path>
							</svg>
							<span>Loading detected scene boundaries and keyframes...</span>
						</div>
					{:else if editor.analyzedScenes.length === 0}
						<div class="text-center py-12 border border-dashed border-[#27272A] rounded-xl p-8 space-y-2">
							<p class="text-sm text-white font-medium">No visual scenes indexed yet</p>
							<p class="text-xs text-[#71717A] max-w-md mx-auto">
								Upload a video via the Ingestion Engine to automatically run FFmpeg scene transition detection and perceptual feature extraction.
							</p>
						</div>
					{:else}
						<div class="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-4">
							{#each editor.analyzedScenes as scene, i}
								<div class="bg-[#141418] border border-[#27272A] rounded-lg overflow-hidden group hover:border-[#CCFF00]/50 transition-all">
									<!-- Keyframe Thumbnail -->
									<div class="relative aspect-video bg-[#18181B] overflow-hidden">
										{#if scene.thumbnail_uri}
											<img
												src={scene.thumbnail_uri}
												alt="Scene {i + 1}"
												class="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300"
												loading="lazy"
											/>
										{:else}
											<div class="w-full h-full flex items-center justify-center text-xs font-mono text-[#52525B]">
												Keyframe #{i + 1}
											</div>
										{/if}

										<!-- Timestamp Pill -->
										<div class="absolute bottom-2 left-2 px-2 py-0.5 rounded bg-black/80 backdrop-blur-sm text-[10px] font-mono font-bold text-white border border-white/10">
											{scene.start_seconds.toFixed(2)}s – {scene.end_seconds.toFixed(2)}s
										</div>

										<!-- Motion Score Badge -->
										{#if scene.motion_score > 0}
											<div class="absolute top-2 right-2 px-1.5 py-0.5 rounded bg-[#CCFF00]/20 text-[#CCFF00] border border-[#CCFF00]/40 text-[9px] font-mono font-bold">
												⚡ {(scene.motion_score * 100).toFixed(0)}% Motion
											</div>
										{/if}
									</div>

									<!-- Scene Info -->
									<div class="p-3 space-y-2">
										<div class="flex items-center justify-between text-xs">
											<span class="font-bold text-white font-mono">Shot #{i + 1}</span>
											<span class="text-[11px] text-[#A1A1AA] font-mono">{scene.duration_seconds.toFixed(2)}s</span>
										</div>

										{#if scene.visual_description}
											<p class="text-[11px] text-[#A1A1AA] line-clamp-1">{scene.visual_description}</p>
										{/if}

										<!-- Visual Tags -->
										{#if scene.visual_tags && scene.visual_tags.length > 0}
											<div class="flex flex-wrap gap-1">
												{#each scene.visual_tags.slice(0, 3) as tag}
													<span class="text-[9px] font-mono px-1.5 py-0.5 rounded bg-[#1F1F23] text-[#71717A]">
														#{tag}
													</span>
												{/each}
											</div>
										{/if}

										<!-- Seek Button -->
										<button
											type="button"
											onclick={() => handleSeek(scene.start_seconds)}
											class="w-full mt-2 py-1.5 rounded bg-[#1F1F23] hover:bg-[#CCFF00] text-[#A1A1AA] hover:text-black font-mono text-[11px] font-bold transition-colors flex items-center justify-center gap-1.5"
										>
											<svg class="w-3 h-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
												<polygon points="5 3 19 12 5 21 5 3"></polygon>
											</svg>
											Seek to Source Time
										</button>
									</div>
								</div>
							{/each}
						</div>
					{/if}
				{/if}

				<!-- Tab 2: Semantic Search -->
				{#if activeTab === 'search'}
					<div class="space-y-5">
						<!-- Search Input -->
						<div class="relative">
							<input
								type="text"
								value={searchQuery}
								oninput={handleSearchInput}
								placeholder="e.g. Find scenes containing a laptop, or where speaker discusses pricing..."
								class="w-full bg-[#18181B] border border-[#27272A] focus:border-[#CCFF00] rounded-lg px-4 py-3 text-white placeholder-[#52525B] text-xs font-mono focus:outline-none focus:ring-1 focus:ring-[#CCFF00]"
							/>
							{#if editor.isSearchingIntelligence}
								<div class="absolute right-3 top-3.5">
									<svg class="animate-spin w-4 h-4 text-[#CCFF00]" viewBox="0 0 24 24" fill="none" stroke="currentColor">
										<circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
										<path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z"></path>
									</svg>
								</div>
							{/if}
						</div>

						<!-- Results Area -->
						{#if !searchQuery.trim()}
							<div class="text-center py-8 text-xs text-[#71717A] font-mono">
								Type a visual concept (e.g. "laptop", "speaker", "bright") or transcript topic to discover footage.
							</div>
						{:else}
							<!-- Visual Scene Matches -->
							<div class="space-y-3">
								<h3 class="text-xs font-mono uppercase tracking-wider text-[#CCFF00] font-bold flex items-center justify-between">
									<span>Visual Scene Matches ({editor.sceneSearchResults.length})</span>
								</h3>

								{#if editor.sceneSearchResults.length === 0}
									<p class="text-xs text-[#71717A] font-mono">No visual scene matches for "{searchQuery}".</p>
								{:else}
									<div class="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-3">
										{#each editor.sceneSearchResults as res}
											<div class="bg-[#141418] border border-[#27272A] rounded-lg p-2.5 space-y-2 hover:border-[#CCFF00]/50 transition-colors">
												<div class="relative aspect-video bg-[#18181B] rounded overflow-hidden">
													{#if res.thumbnail_uri}
														<img src={res.thumbnail_uri} alt="Match" class="w-full h-full object-cover" />
													{/if}
													<div class="absolute bottom-1 left-1 px-1.5 py-0.5 rounded bg-black/80 text-[10px] font-mono text-white">
														{res.start_seconds.toFixed(2)}s – {res.end_seconds.toFixed(2)}s
													</div>
													{#if res.similarity_score}
														<div class="absolute top-1 right-1 px-1 py-0.5 rounded bg-[#CCFF00] text-black font-mono font-bold text-[9px]">
															{(res.similarity_score * 100).toFixed(0)}% match
														</div>
													{/if}
												</div>

												<p class="text-[11px] text-[#A1A1AA] line-clamp-2">{res.visual_description}</p>

												<button
													type="button"
													onclick={() => handleSeek(res.start_seconds)}
													class="w-full py-1 rounded bg-[#1F1F23] hover:bg-[#CCFF00] text-[#A1A1AA] hover:text-black font-mono text-[10px] font-bold transition-colors"
												>
													Seek to {res.start_seconds.toFixed(1)}s
												</button>
											</div>
										{/each}
									</div>
								{/if}
							</div>

							<!-- Spoken Transcript Matches -->
							<div class="space-y-3 pt-4 border-t border-[#1F1F23]">
								<h3 class="text-xs font-mono uppercase tracking-wider text-[#FEE440] font-bold">
									Spoken Transcript Moments ({editor.transcriptSearchResults.length})
								</h3>

								{#if editor.transcriptSearchResults.length === 0}
									<p class="text-xs text-[#71717A] font-mono">No spoken transcript occurrences for "{searchQuery}".</p>
								{:else}
									<div class="space-y-2 max-h-60 overflow-y-auto pr-1">
										{#each editor.transcriptSearchResults as item}
											<div class="p-3 rounded-lg bg-[#141418] border border-[#27272A] flex items-center justify-between text-xs font-mono hover:border-[#FEE440]/40 transition-colors">
												<div class="space-y-1 max-w-[75%]">
													<div class="flex items-center gap-2">
														<span class="px-1.5 py-0.5 rounded bg-[#27272A] text-[#FEE440] text-[10px] font-bold">
															{item.speaker_id}
														</span>
														<span class="text-[11px] text-[#71717A]">
															{item.start_seconds.toFixed(2)}s – {item.end_seconds.toFixed(2)}s
														</span>
													</div>
													<p class="text-[#E4E4E7] leading-relaxed">"{item.text}"</p>
												</div>

												<button
													type="button"
													onclick={() => handleSeek(item.start_seconds)}
													class="px-3 py-1.5 rounded bg-[#1F1F23] hover:bg-[#FEE440] text-[#A1A1AA] hover:text-black font-mono text-xs font-bold transition-colors shrink-0"
												>
													Seek
												</button>
											</div>
										{/each}
									</div>
								{/if}
							</div>
						{/if}
					</div>
				{/if}

				<!-- Tab 3: Model Capabilities & Integrity Status -->
				{#if activeTab === 'status'}
					<div class="space-y-4">
						<div class="p-3.5 bg-[#141418] border border-[#27272A] rounded-lg">
							<h3 class="text-xs font-mono uppercase tracking-wider text-[#CCFF00] font-bold mb-2">
								Analysis Transparency & Model Integrity
							</h3>
							<p class="text-xs text-[#A1A1AA] leading-relaxed">
								FRAMORA enforces honest model capability reporting. Features are only claimed when inference genuinely ran in your environment without fabrication or paid API proxies.
							</p>
						</div>

						{#if editor.analysisStatus}
							<div class="space-y-2">
								<span class="block text-xs font-mono uppercase tracking-wider text-[#71717A]">
									Registered Engine Pipelines
								</span>
								<div class="space-y-2">
									{#each editor.analysisStatus.capabilities as cap}
										<div class="p-3 rounded-lg bg-[#141418] border border-[#27272A] flex items-center justify-between text-xs font-mono">
											<div class="space-y-0.5">
												<div class="flex items-center gap-2">
													<span class="font-bold text-white">{cap.name}</span>
													<span class="text-[10px] text-[#71717A]">({cap.provider})</span>
												</div>
												<p class="text-[11px] text-[#A1A1AA]">{cap.description}</p>
											</div>

											<div class="flex items-center gap-2 shrink-0">
												{#if cap.status === 'active'}
													<span class="px-2 py-0.5 rounded bg-[#CCFF00]/10 text-[#CCFF00] border border-[#CCFF00]/30 text-[10px] font-bold uppercase">
														ACTIVE
													</span>
												{:else if cap.status === 'fallback'}
													<span class="px-2 py-0.5 rounded bg-blue-500/10 text-blue-400 border border-blue-500/30 text-[10px] font-bold uppercase">
														FALLBACK
													</span>
												{:else}
													<span class="px-2 py-0.5 rounded bg-[#27272A] text-[#71717A] text-[10px] font-bold uppercase">
														OPTIONAL (UNLOADED)
													</span>
												{/if}
											</div>
										</div>
									{/each}
								</div>
							</div>
						{/if}
					</div>
				{/if}
			</div>

			<!-- Footer -->
			<div class="flex items-center justify-between px-6 py-4 border-t border-[#1F1F23] bg-[#141418]">
				<span class="text-[11px] font-mono text-[#52525B]">
					All intelligence timestamps map directly to original source stream PTS coordinates.
				</span>

				<button
					type="button"
					onclick={() => editor.closeIntelligenceModal()}
					class="px-4 py-2 rounded-lg bg-[#27272A] hover:bg-[#3F3F46] text-[#A1A1AA] hover:text-white font-mono text-xs font-bold transition-colors"
				>
					Close
				</button>
			</div>
		</div>
	</div>
{/if}

<style>
	@keyframes fadeIn {
		from { opacity: 0; transform: scale(0.98); }
		to { opacity: 1; transform: scale(1); }
	}
	.animate-fade-in {
		animation: fadeIn 0.15s ease-out forwards;
	}
</style>
