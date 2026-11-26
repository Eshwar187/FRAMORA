<script lang="ts">
	import { editor } from '$lib/stores/editorStore.svelte';
	import { onMount } from 'svelte';

	let activeTab = $state<'scenes' | 'search' | 'audio' | 'status'>('scenes');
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
		}, 250);
	}

	function handleSeek(seconds: number) {
		editor.seekToSourceTimestamp(seconds);
	}

	function getShotBadgeClass(shotType?: string | null): string {
		switch (shotType) {
			case 'close_up':
				return 'bg-[#D4FF00]/15 text-[#D4FF00] border-[#D4FF00]/40';
			case 'wide_shot':
				return 'bg-blue-500/15 text-blue-400 border-blue-500/40';
			default:
				return 'bg-purple-500/15 text-purple-300 border-purple-500/40';
		}
	}

	function getMatchBadgeClass(matchType?: string | null): string {
		switch (matchType) {
			case 'hybrid':
				return 'bg-[#D4FF00] text-black font-bold';
			case 'transcript_keyword':
				return 'bg-[#FEE440] text-black font-bold';
			case 'visual_tag':
				return 'bg-cyan-400 text-black font-bold';
			case 'neural_embedding':
				return 'bg-emerald-400 text-black font-bold';
			default:
				return 'bg-zinc-700 text-zinc-200';
		}
	}

	function formatMatchTypeLabel(matchType?: string | null): string {
		switch (matchType) {
			case 'hybrid':
				return 'Hybrid Match';
			case 'transcript_keyword':
				return 'Transcript Match';
			case 'visual_tag':
				return 'Visual Tag Match';
			case 'neural_embedding':
				return 'Neural Embedding';
			case 'perceptual_embedding':
				return 'Perceptual Feature';
			default:
				return 'Semantic Match';
		}
	}
</script>

{#if editor.isIntelligenceModalOpen}
	<!-- Modal Backdrop -->
	<div
		class="intel-backdrop animate-fade-in"
		role="dialog"
		aria-modal="true"
		aria-labelledby="intelligence-modal-title"
		onclick={(e) => {
			if (e.target === e.currentTarget) editor.closeIntelligenceModal();
		}}
	>
		<!-- Modal Container -->
		<div class="intel-dialog">
			<!-- Header -->
			<div class="flex items-center justify-between px-6 py-4 border-b border-[#1F1F23] bg-[#121216]">
				<div class="flex items-center gap-3">
					<div class="w-9 h-9 rounded-xl bg-[#D4FF00]/10 border border-[#D4FF00]/30 flex items-center justify-center text-[#D4FF00]">
						<svg class="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
							<path d="M12 2v4M12 18v4M4.93 4.93l2.83 2.83M16.24 16.24l2.83 2.83M2 12h4M18 12h4M4.93 19.07l2.83-2.83M16.24 7.76l2.83-2.83"/>
						</svg>
					</div>
					<div>
						<h2 id="intelligence-modal-title" class="text-sm font-semibold tracking-wide text-white flex items-center gap-2">
							Media Intelligence Engine
							<span class="text-[10px] font-mono px-2 py-0.5 rounded-full bg-[#1F1F24] text-[#D4FF00] border border-[#D4FF00]/30">
								PHASE 2J.1
							</span>
						</h2>
						<p class="text-xs text-[#8E8E93]">
							Scene boundary understanding, transcript alignment, acoustic profile & multimodal search
						</p>
					</div>
				</div>

				<!-- Navigation Tabs -->
				<div class="flex items-center gap-1 bg-[#18181C] p-1 rounded-xl border border-[#27272A]">
					<button
						type="button"
						onclick={() => (activeTab = 'scenes')}
						class="px-3 py-1.5 rounded-lg text-xs font-mono transition-colors {activeTab === 'scenes' ? 'bg-[#27272A] text-[#D4FF00] font-semibold' : 'text-[#A1A1AA] hover:text-white'}"
					>
						Scenes ({editor.analyzedScenes.length})
					</button>
					<button
						type="button"
						onclick={() => (activeTab = 'search')}
						class="px-3 py-1.5 rounded-lg text-xs font-mono transition-colors {activeTab === 'search' ? 'bg-[#27272A] text-[#D4FF00] font-semibold' : 'text-[#A1A1AA] hover:text-white'}"
					>
						Footage Search
					</button>
					<button
						type="button"
						onclick={() => (activeTab = 'audio')}
						class="px-3 py-1.5 rounded-lg text-xs font-mono transition-colors {activeTab === 'audio' ? 'bg-[#27272A] text-[#D4FF00] font-semibold' : 'text-[#A1A1AA] hover:text-white'}"
					>
						Audio Intelligence
					</button>
					<button
						type="button"
						onclick={() => (activeTab = 'status')}
						class="px-3 py-1.5 rounded-lg text-xs font-mono transition-colors {activeTab === 'status' ? 'bg-[#27272A] text-[#D4FF00] font-semibold' : 'text-[#A1A1AA] hover:text-white'}"
					>
						Capabilities
					</button>
				</div>

				<!-- Close Button -->
				<button
					type="button"
					onclick={() => editor.closeIntelligenceModal()}
					class="p-2 rounded-xl text-[#71717A] hover:text-white hover:bg-[#27272A] transition-colors"
					aria-label="Close dialog"
				>
					<svg class="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
						<line x1="18" y1="6" x2="6" y2="18"></line>
						<line x1="6" y1="6" x2="18" y2="18"></line>
					</svg>
				</button>
			</div>

			<!-- Body -->
			<div class="p-6 overflow-y-auto flex-1 min-h-0 text-sm space-y-6">
				<!-- Tab 1: Visual Scenes Browser -->
				{#if activeTab === 'scenes'}
					{#if editor.isLoadingScenes}
						<div class="flex flex-col items-center justify-center py-16 text-[#71717A] font-mono text-xs gap-3">
							<svg class="animate-spin w-6 h-6 text-[#D4FF00]" viewBox="0 0 24 24" fill="none" stroke="currentColor">
								<circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
								<path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z"></path>
							</svg>
							<span>Aligning scene cuts, keyframes, and spoken dialogue...</span>
						</div>
					{:else if editor.analyzedScenes.length === 0}
						<div class="text-center py-16 border border-dashed border-[#27272A] rounded-2xl p-8 space-y-3">
							<div class="w-12 h-12 mx-auto rounded-full bg-[#18181C] flex items-center justify-center text-[#71717A]">
								<svg class="w-6 h-6" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
									<rect x="2" y="2" width="20" height="20" rx="2.18" ry="2.18"></rect>
									<line x1="7" y1="2" x2="7" y2="22"></line>
									<line x1="17" y1="2" x2="17" y2="22"></line>
									<line x1="2" y1="12" x2="22" y2="12"></line>
								</svg>
							</div>
							<p class="text-sm text-white font-medium">No visual scenes indexed yet</p>
							<p class="text-xs text-[#71717A] max-w-md mx-auto">
								Upload a video to trigger FFmpeg cut boundary detection, keyframe extraction, and sub-frame transcript alignment.
							</p>
						</div>
					{:else}
						<div class="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-4">
							{#each editor.analyzedScenes as scene, i}
								<div class="bg-[#121216] border border-[#27272A] rounded-xl overflow-hidden group hover:border-[#D4FF00]/50 transition-all flex flex-col justify-between">
									<!-- Thumbnail with Badges -->
									<div class="relative aspect-video bg-[#18181C] overflow-hidden">
										{#if scene.thumbnail_uri}
											<img
												src={scene.thumbnail_uri}
												alt="Scene {i + 1}"
												class="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300"
												loading="lazy"
											/>
										{:else}
											<div class="w-full h-full flex items-center justify-center text-xs font-mono text-[#52525B]">
												Poster Frame #{i + 1}
											</div>
										{/if}

										<!-- Timestamp Pill -->
										<div class="absolute bottom-2 left-2 px-2 py-0.5 rounded-md bg-black/85 backdrop-blur-sm text-[10px] font-mono font-bold text-white border border-white/10">
											{scene.start_seconds.toFixed(2)}s – {scene.end_seconds.toFixed(2)}s
										</div>

										<!-- Shot Type Badge -->
										<div class="absolute top-2 left-2 px-2 py-0.5 rounded-md text-[9px] font-mono font-bold uppercase border {getShotBadgeClass(scene.shot_type)}">
											{(scene.shot_type || 'medium_shot').replace('_', ' ')}
										</div>

										<!-- Motion Score Badge -->
										{#if scene.motion_score > 0}
											<div class="absolute top-2 right-2 px-1.5 py-0.5 rounded-md bg-black/80 text-[#D4FF00] border border-[#D4FF00]/30 text-[9px] font-mono font-bold">
												⚡ {(scene.motion_score * 100).toFixed(0)}% Motion
											</div>
										{/if}
									</div>

									<!-- Scene Content & Aligned Dialogue -->
									<div class="p-3.5 space-y-2.5 flex-1 flex flex-col justify-between">
										<div class="space-y-1.5">
											<div class="flex items-center justify-between text-xs">
												<span class="font-bold text-white font-mono">Shot #{i + 1}</span>
												<span class="text-[11px] text-[#8E8E93] font-mono">{scene.duration_seconds.toFixed(2)}s</span>
											</div>

											<!-- Aligned Spoken Dialogue -->
											{#if scene.aligned_transcript}
												<div class="p-2 rounded-lg bg-[#18181E] border border-[#27272A] text-xs text-[#E4E4E7]">
													<div class="flex items-center gap-1.5 text-[10px] font-mono text-[#D4FF00] mb-0.5 font-bold">
														<span>💬 {scene.speaker_id || 'Speaker 1'}</span>
														<span class="text-[#71717A]">({scene.spoken_words_count} words)</span>
													</div>
													<p class="line-clamp-2 text-[11px] text-[#A1A1AA] italic">"{scene.aligned_transcript}"</p>
												</div>
											{:else if scene.visual_description}
												<p class="text-[11px] text-[#8E8E93] line-clamp-2">{scene.visual_description}</p>
											{/if}

											<!-- Visual Tags -->
											{#if scene.visual_tags && scene.visual_tags.length > 0}
												<div class="flex flex-wrap gap-1 pt-1">
													{#each scene.visual_tags.slice(0, 3) as tag}
														<span class="text-[9px] font-mono px-1.5 py-0.5 rounded bg-[#1C1C22] text-[#8E8E93]">
															#{tag}
														</span>
													{/each}
												</div>
											{/if}
										</div>

										<!-- Seek Button -->
										<button
											type="button"
											onclick={() => handleSeek(scene.start_seconds)}
											class="w-full mt-2 py-1.5 rounded-lg bg-[#1F1F24] hover:bg-[#D4FF00] text-[#A1A1AA] hover:text-black font-mono text-xs font-bold transition-colors flex items-center justify-center gap-1.5"
										>
											<svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
												<polygon points="5 3 19 12 5 21 5 3"></polygon>
											</svg>
											Seek to {scene.start_seconds.toFixed(1)}s
										</button>
									</div>
								</div>
							{/each}
						</div>
					{/if}
				{/if}

				<!-- Tab 2: Multimodal Footage Search -->
				{#if activeTab === 'search'}
					<div class="space-y-5">
						<!-- Search Input -->
						<div class="relative">
							<div class="absolute left-4 top-3.5 text-[#71717A]">
								<svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
									<circle cx="11" cy="11" r="8"></circle>
									<line x1="21" y1="21" x2="16.65" y2="16.65"></line>
								</svg>
							</div>
							<input
								type="text"
								value={searchQuery}
								oninput={handleSearchInput}
								placeholder="Search footage by spoken phrase (e.g. 'pricing model'), visual concept ('laptop', 'warm lighting'), or shot type..."
								class="w-full bg-[#141418] border border-[#27272A] focus:border-[#D4FF00] rounded-xl pl-11 pr-10 py-3 text-white placeholder-[#52525B] text-xs font-mono focus:outline-none focus:ring-1 focus:ring-[#D4FF00] transition-colors"
							/>
							{#if editor.isSearchingIntelligence}
								<div class="absolute right-3.5 top-3.5">
									<svg class="animate-spin w-4 h-4 text-[#D4FF00]" viewBox="0 0 24 24" fill="none" stroke="currentColor">
										<circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
										<path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z"></path>
									</svg>
								</div>
							{/if}
						</div>

						<!-- Results Area -->
						{#if !searchQuery.trim()}
							<div class="text-center py-12 text-xs text-[#71717A] font-mono space-y-2">
								<p class="text-white font-medium">Multimodal Natural Language Search</p>
								<p class="max-w-md mx-auto">
									Matches spoken dialogue keywords, visual concept tags, shot composition, and 512-dimensional vector embeddings with transparent confidence scoring.
								</p>
							</div>
						{:else}
							<!-- Matched Scenes -->
							<div class="space-y-3">
								<h3 class="text-xs font-mono uppercase tracking-wider text-[#D4FF00] font-bold flex items-center justify-between">
									<span>Discovered Footage Moments ({editor.sceneSearchResults.length})</span>
								</h3>

								{#if editor.sceneSearchResults.length === 0}
									<p class="text-xs text-[#71717A] font-mono py-4">No matching footage found for "{searchQuery}".</p>
								{:else}
									<div class="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-3">
										{#each editor.sceneSearchResults as res}
											<div class="bg-[#121216] border border-[#27272A] rounded-xl p-3 space-y-2.5 hover:border-[#D4FF00]/50 transition-colors flex flex-col justify-between">
												<div class="space-y-2">
													<!-- Thumbnail & Badges -->
													<div class="relative aspect-video bg-[#18181C] rounded-lg overflow-hidden">
														{#if res.thumbnail_uri}
															<img src={res.thumbnail_uri} alt="Match" class="w-full h-full object-cover" />
														{/if}
														<div class="absolute bottom-1.5 left-1.5 px-2 py-0.5 rounded bg-black/85 text-[10px] font-mono text-white">
															{res.start_seconds.toFixed(2)}s – {res.end_seconds.toFixed(2)}s
														</div>
														{#if res.similarity_score}
															<div class="absolute top-1.5 right-1.5 px-1.5 py-0.5 rounded text-[9px] font-mono {getMatchBadgeClass(res.match_type)}">
																{(res.similarity_score * 100).toFixed(0)}% Match
															</div>
														{/if}
													</div>

													<!-- Match Type Pill -->
													<div class="flex items-center gap-1.5">
														<span class="text-[9px] font-mono px-2 py-0.5 rounded-full uppercase {getMatchBadgeClass(res.match_type)}">
															{formatMatchTypeLabel(res.match_type)}
														</span>
														{#if res.filename}
															<span class="text-[9px] font-mono text-[#71717A] truncate">
																{res.filename}
															</span>
														{/if}
													</div>

													<!-- Match Explanation -->
													{#if res.match_explanation}
														<p class="text-[11px] text-[#A1A1AA] font-mono line-clamp-2">
															{res.match_explanation}
														</p>
													{/if}

													<!-- Aligned Dialogue Quote -->
													{#if res.aligned_transcript}
														<p class="text-[11px] text-white italic bg-[#18181E] p-2 rounded-lg border border-[#27272A] line-clamp-2">
															"{res.aligned_transcript}"
														</p>
													{/if}
												</div>

												<!-- Seek Button -->
												<button
													type="button"
													onclick={() => handleSeek(res.start_seconds)}
													class="w-full py-1.5 rounded-lg bg-[#1F1F24] hover:bg-[#D4FF00] text-[#A1A1AA] hover:text-black font-mono text-[11px] font-bold transition-colors flex items-center justify-center gap-1"
												>
													Seek to Timeline ({res.start_seconds.toFixed(1)}s)
												</button>
											</div>
										{/each}
									</div>
								{/if}
							</div>

							<!-- Spoken Transcript Exact Hits -->
							<div class="space-y-3 pt-4 border-t border-[#1F1F23]">
								<h3 class="text-xs font-mono uppercase tracking-wider text-[#FEE440] font-bold">
									Spoken Utterances ({editor.transcriptSearchResults.length})
								</h3>

								{#if editor.transcriptSearchResults.length === 0}
									<p class="text-xs text-[#71717A] font-mono">No direct speech transcript hits for "{searchQuery}".</p>
								{:else}
									<div class="space-y-2 max-h-60 overflow-y-auto pr-1">
										{#each editor.transcriptSearchResults as item}
											<div class="p-3 rounded-xl bg-[#121216] border border-[#27272A] flex items-center justify-between text-xs font-mono hover:border-[#FEE440]/40 transition-colors">
												<div class="space-y-1 max-w-[75%]">
													<div class="flex items-center gap-2">
														<span class="px-2 py-0.5 rounded-md bg-[#27272A] text-[#FEE440] text-[10px] font-bold">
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
													class="px-3.5 py-1.5 rounded-lg bg-[#1F1F24] hover:bg-[#FEE440] text-[#A1A1AA] hover:text-black font-mono text-xs font-bold transition-colors shrink-0"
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

				<!-- Tab 3: Audio Intelligence & Acoustic Profile -->
				{#if activeTab === 'audio'}
					<div class="space-y-5">
						{#if editor.audioIntelligence}
							<div class="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-4">
								<!-- Speech Density -->
								<div class="p-4 rounded-xl bg-[#121216] border border-[#27272A] space-y-1">
									<span class="text-[10px] font-mono uppercase tracking-wider text-[#71717A]">Speech Density</span>
									<div class="text-2xl font-bold text-[#D4FF00] font-mono">
										{editor.audioIntelligence.speech_density_pct.toFixed(1)}%
									</div>
									<div class="w-full bg-[#1F1F24] h-1.5 rounded-full overflow-hidden mt-2">
										<div class="bg-[#D4FF00] h-full" style="width: {editor.audioIntelligence.speech_density_pct}%"></div>
									</div>
								</div>

								<!-- Silence Intervals Count -->
								<div class="p-4 rounded-xl bg-[#121216] border border-[#27272A] space-y-1">
									<span class="text-[10px] font-mono uppercase tracking-wider text-[#71717A]">Silence Intervals</span>
									<div class="text-2xl font-bold text-white font-mono">
										{editor.audioIntelligence.silence_intervals_count}
									</div>
									<span class="text-[11px] text-[#71717A] font-mono">
										{editor.audioIntelligence.total_silence_seconds.toFixed(1)}s total pause
									</span>
								</div>

								<!-- Average Loudness RMS -->
								<div class="p-4 rounded-xl bg-[#121216] border border-[#27272A] space-y-1">
									<span class="text-[10px] font-mono uppercase tracking-wider text-[#71717A]">Average RMS Level</span>
									<div class="text-2xl font-bold text-white font-mono">
										{editor.audioIntelligence.average_rms_db.toFixed(1)} dBFS
									</div>
									<span class="text-[11px] text-[#71717A] font-mono">
										Peak: {editor.audioIntelligence.peak_db.toFixed(1)} dBFS
									</span>
								</div>

								<!-- Audio Health Status -->
								<div class="p-4 rounded-xl bg-[#121216] border border-[#27272A] space-y-1">
									<span class="text-[10px] font-mono uppercase tracking-wider text-[#71717A]">Audio Profile</span>
									<div class="text-lg font-bold font-mono uppercase flex items-center gap-2 pt-1">
										{#if editor.audioIntelligence.audio_health === 'optimal'}
											<span class="text-emerald-400">● Optimal</span>
										{:else if editor.audioIntelligence.audio_health === 'quiet'}
											<span class="text-amber-400">● Low Level</span>
										{:else}
											<span class="text-rose-400">● Hot / Peaking</span>
										{/if}
									</div>
									<span class="text-[10px] text-[#71717A] font-mono">
										48kHz PCM Stem
									</span>
								</div>
							</div>

							<!-- Silence Intervals Table -->
							<div class="space-y-3">
								<h3 class="text-xs font-mono uppercase tracking-wider text-white font-bold flex items-center justify-between">
									<span>Detected Silence Intervals ({editor.audioIntelligence.silence_intervals.length})</span>
								</h3>

								{#if editor.audioIntelligence.silence_intervals.length === 0}
									<p class="text-xs text-[#71717A] font-mono py-4">No acoustic pauses > 0.5s detected.</p>
								{:else}
									<div class="space-y-2 max-h-64 overflow-y-auto pr-1">
										{#each editor.audioIntelligence.silence_intervals as si, idx}
											<div class="p-3 rounded-xl bg-[#121216] border border-[#27272A] flex items-center justify-between text-xs font-mono hover:border-[#D4FF00]/40 transition-colors">
												<div class="flex items-center gap-3">
													<span class="text-[#71717A]">#{idx + 1}</span>
													<span class="text-white font-bold">{si.start_seconds.toFixed(2)}s – {si.end_seconds.toFixed(2)}s</span>
													<span class="px-2 py-0.5 rounded bg-[#1F1F24] text-[#A1A1AA] text-[10px]">
														Pause: {si.duration_seconds.toFixed(2)}s
													</span>
												</div>
												<button
													type="button"
													onclick={() => handleSeek(si.start_seconds)}
													class="px-3 py-1 rounded-lg bg-[#1F1F24] hover:bg-[#D4FF00] text-[#A1A1AA] hover:text-black font-mono text-xs font-bold transition-colors"
												>
													Seek
												</button>
											</div>
										{/each}
									</div>
								{/if}
							</div>
						{:else}
							<div class="text-center py-12 text-xs text-[#71717A] font-mono">
								Acoustic intelligence data will appear once the audio stem is analyzed.
							</div>
						{/if}
					</div>
				{/if}

				<!-- Tab 4: Capabilities & Model Integrity -->
				{#if activeTab === 'status'}
					<div class="space-y-4">
						<div class="p-4 bg-[#121216] border border-[#27272A] rounded-xl space-y-1">
							<h3 class="text-xs font-mono uppercase tracking-wider text-[#D4FF00] font-bold">
								Zero Fabrication & Capability Transparency
							</h3>
							<p class="text-xs text-[#A1A1AA] leading-relaxed">
								FRAMORA enforces honest model capability reporting. Features are strictly attributed to their genuine provider (Whisper, FFmpeg, or deterministic acoustic engines) with no marketing inflation.
							</p>
						</div>

						{#if editor.analysisStatus}
							<div class="space-y-2">
								<span class="block text-xs font-mono uppercase tracking-wider text-[#71717A]">
									Engine Pipeline Registrations
								</span>
								<div class="space-y-2">
									{#each editor.analysisStatus.capabilities as cap}
										<div class="p-3.5 rounded-xl bg-[#121216] border border-[#27272A] flex items-center justify-between text-xs font-mono">
											<div class="space-y-0.5 max-w-[70%]">
												<div class="flex items-center gap-2">
													<span class="font-bold text-white">{cap.name}</span>
													<span class="text-[10px] text-[#71717A]">({cap.provider})</span>
												</div>
												<p class="text-[11px] text-[#A1A1AA]">{cap.description}</p>
											</div>

											<div class="flex items-center gap-2 shrink-0">
												{#if cap.status === 'active'}
													<span class="px-2.5 py-0.5 rounded-full bg-[#D4FF00]/15 text-[#D4FF00] border border-[#D4FF00]/30 text-[10px] font-bold uppercase">
														ACTIVE
													</span>
												{:else if cap.status === 'fallback'}
													<span class="px-2.5 py-0.5 rounded-full bg-blue-500/15 text-blue-400 border border-blue-500/30 text-[10px] font-bold uppercase">
														FALLBACK
													</span>
												{:else}
													<span class="px-2.5 py-0.5 rounded-full bg-[#27272A] text-[#71717A] text-[10px] font-bold uppercase">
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
			<div class="flex items-center justify-between px-6 py-4 border-t border-[#1F1F23] bg-[#121216]">
				<span class="text-[11px] font-mono text-[#71717A]">
					All intelligence timestamps anchor directly to native source stream PTS coordinates.
				</span>

				<button
					type="button"
					onclick={() => editor.closeIntelligenceModal()}
					class="px-5 py-2 rounded-xl bg-[#1F1F24] hover:bg-[#27272A] text-[#A1A1AA] hover:text-white font-mono text-xs font-bold transition-colors"
				>
					Close
				</button>
			</div>
		</div>
	</div>
{/if}

<style>
	.intel-backdrop {
		position: fixed;
		inset: 0;
		z-index: var(--z-modal, 60);
		display: flex;
		align-items: center;
		justify-content: center;
		padding: 1rem;
		background: rgba(5, 5, 8, 0.85);
		backdrop-filter: blur(8px);
		overflow-y: auto;
	}

	.intel-dialog {
		position: relative;
		width: 100%;
		max-width: 920px;
		max-height: min(90dvh, 780px);
		background: #0f0f15;
		border: 1px solid var(--border-medium);
		border-radius: var(--radius-md);
		box-shadow: var(--shadow-modal);
		display: flex;
		flex-direction: column;
		overflow: hidden;
		color: var(--text-primary);
	}

	.intel-dialog :global(svg) {
		width: 16px;
		height: 16px;
		flex-shrink: 0;
	}

	.intel-dialog :global(button) {
		cursor: pointer;
		font-family: var(--font-mono);
		border-radius: var(--radius-sm);
		padding: 0.4rem 0.75rem;
		border: 1px solid var(--border-subtle);
		background: #171722;
		color: var(--text-secondary);
		display: inline-flex;
		align-items: center;
		gap: 0.4rem;
		font-size: 0.75rem;
	}

	.intel-dialog :global(button:hover:not(:disabled)) {
		color: var(--text-primary);
		border-color: var(--border-medium);
	}

	.intel-dialog :global(input),
	.intel-dialog :global(select) {
		background: #08080c;
		border: 1px solid var(--border-medium);
		border-radius: var(--radius-sm);
		color: var(--text-primary);
		padding: 0.5rem 0.75rem;
		font-size: 0.8rem;
	}

	.intel-dialog :global(.flex) { display: flex; }
	.intel-dialog :global(.items-center) { align-items: center; }
	.intel-dialog :global(.justify-between) { justify-content: space-between; }
	.intel-dialog :global(.gap-1) { gap: 0.25rem; }
	.intel-dialog :global(.gap-2) { gap: 0.5rem; }
	.intel-dialog :global(.gap-3) { gap: 0.75rem; }
	.intel-dialog :global(.p-6) { padding: 1.25rem; }
	.intel-dialog :global(.px-6) { padding-left: 1.25rem; padding-right: 1.25rem; }
	.intel-dialog :global(.py-4) { padding-top: 0.9rem; padding-bottom: 0.9rem; }
	.intel-dialog :global(.overflow-y-auto) { overflow-y: auto; }
	.intel-dialog :global(.flex-1) { flex: 1; }
	.intel-dialog :global(.min-h-0) { min-height: 0; }
	.intel-dialog :global(.space-y-4 > * + *) { margin-top: 1rem; }
	.intel-dialog :global(.grid) { display: grid; gap: 0.75rem; }

	@keyframes fadeIn {
		from { opacity: 0; transform: scale(0.98); }
		to { opacity: 1; transform: scale(1); }
	}
	.animate-fade-in {
		animation: fadeIn 0.15s ease-out forwards;
	}
</style>
