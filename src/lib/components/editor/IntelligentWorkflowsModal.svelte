<script lang="ts">
	import { editor } from '$lib/stores/editorStore.svelte';
	import { buildBackendUrl } from '$lib/config/api';
	import {
		Wand2, Scissors, Anchor, Film, Download, X, AlertCircle, CheckCircle2,
		Sparkles, Play, Flame, Layers, Clock, Volume2, ArrowRight, RefreshCw
	} from 'lucide-svelte';

	let targetDuration = $state<15 | 30 | 45 | 60>(30);
	let shortsAspectRatio = $state<'9:16' | '1:1' | '16:9'>('9:16');
	let includeCaptions = $state<boolean>(true);

	let silenceThreshold = $state<number>(0.6);
	let silencePadding = $state<number>(120);

	let hookWindow = $state<number>(20.0);

	let brollMinDuration = $state<number>(2.0);
	let brollMaxDuration = $state<number>(5.0);
	let brollTopicQuery = $state<string>('');
	let brollIncludeLibrary = $state<boolean>(true);
	let coverageThreshold = $state<number>(7.5);

	let exportPreset = $state<'9:16_vertical' | '1:1_square' | '16:9_landscape'>('9:16_vertical');
	let exportQuality = $state<'preview' | 'final_master'>('final_master');
	let exportBurnCaptions = $state<boolean>(true);

	function formatSec(sec: number): string {
		const m = Math.floor(sec / 60);
		const s = Math.floor(sec % 60);
		const ms = Math.floor((sec % 1) * 10);
		return `${m}:${s.toString().padStart(2, '0')}.${ms}`;
	}
</script>

{#if editor.isWorkflowsModalOpen}
	<div
		class="modal-backdrop"
		role="dialog"
		aria-modal="true"
		aria-labelledby="workflows-modal-title"
	>
		<button
			type="button"
			class="backdrop-dismiss"
			aria-label="Close modal backdrop"
			onclick={() => editor.closeWorkflowsModal()}
		></button>
		<div class="modal-card">
			<!-- Header -->
			<div class="modal-header">
				<div class="header-title-group">
					<div class="badge-icon">
						<Wand2 size={16} class="wand-icon" />
					</div>
					<div>
						<h2 id="workflows-modal-title">INTELLIGENT EDITING WORKFLOWS</h2>
						<p class="subtitle">Multi-factor Shorts generation, silence extraction, hook optimization & B-roll orchestration</p>
					</div>
				</div>
				<button type="button" class="close-btn" onclick={() => editor.closeWorkflowsModal()}>
					<X size={18} />
				</button>
			</div>

			<!-- Navigation Tabs -->
			<div class="workflow-tabs">
				<button
					type="button"
					class="tab-btn"
					class:active={editor.activeWorkflowTab === 'shorts'}
					onclick={() => editor.activeWorkflowTab = 'shorts'}
				>
					<Sparkles size={14} />
					<span>AUTO SHORTS</span>
				</button>
				<button
					type="button"
					class="tab-btn"
					class:active={editor.activeWorkflowTab === 'silence'}
					onclick={() => editor.activeWorkflowTab = 'silence'}
				>
					<Scissors size={14} />
					<span>REMOVE SILENCE</span>
				</button>
				<button
					type="button"
					class="tab-btn"
					class:active={editor.activeWorkflowTab === 'hooks'}
					onclick={() => editor.activeWorkflowTab = 'hooks'}
				>
					<Anchor size={14} />
					<span>HOOK OPTIMIZER</span>
				</button>
				<button
					type="button"
					class="tab-btn"
					class:active={editor.activeWorkflowTab === 'broll'}
					onclick={() => editor.activeWorkflowTab = 'broll'}
				>
					<Film size={14} />
					<span>B-ROLL MATCHER</span>
				</button>
				<button
					type="button"
					class="tab-btn"
					class:active={editor.activeWorkflowTab === 'export'}
					onclick={() => editor.activeWorkflowTab = 'export'}
				>
					<Download size={14} />
					<span>EXPORT MASTER</span>
				</button>
			</div>

			<!-- Error Banner -->
			{#if editor.workflowError}
				<div class="error-banner">
					<AlertCircle size={15} />
					<span>{editor.workflowError}</span>
				</div>
			{/if}

			<!-- Tab 1: Auto Shorts -->
			{#if editor.activeWorkflowTab === 'shorts'}
				<div class="tab-content">
					<div class="controls-panel">
						<div class="control-row">
							<div class="control-col">
								<label for="short-dur-select">Target Duration:</label>
								<div class="pill-group" id="short-dur-select">
									{#each [15, 30, 45, 60] as dur}
										<button
											type="button"
											class="pill-choice"
											class:active={targetDuration === dur}
											onclick={() => targetDuration = dur as 15 | 30 | 45 | 60}
										>
											{dur}s
										</button>
									{/each}
								</div>
							</div>

							<div class="control-col">
								<label for="short-aspect-select">Aspect Ratio:</label>
								<div class="pill-group" id="short-aspect-select">
									<button
										type="button"
										class="pill-choice"
										class:active={shortsAspectRatio === '9:16'}
										onclick={() => shortsAspectRatio = '9:16'}
									>
										9:16 Vertical
									</button>
									<button
										type="button"
										class="pill-choice"
										class:active={shortsAspectRatio === '1:1'}
										onclick={() => shortsAspectRatio = '1:1'}
									>
										1:1 Square
									</button>
									<button
										type="button"
										class="pill-choice"
										class:active={shortsAspectRatio === '16:9'}
										onclick={() => shortsAspectRatio = '16:9'}
									>
										16:9 Cinema
									</button>
								</div>
							</div>

							<div class="control-col checkbox-col">
								<label class="checkbox-label">
									<input type="checkbox" bind:checked={includeCaptions} />
									<span>Auto Caption Overlays</span>
								</label>
							</div>
						</div>

						<button
							type="button"
							class="primary-action-btn"
							disabled={editor.isGeneratingShorts}
							onclick={() => editor.runShortsGeneration(targetDuration, 3, shortsAspectRatio, includeCaptions)}
						>
							{#if editor.isGeneratingShorts}
								<RefreshCw size={15} class="spin-icon" />
								<span>DISCOVERING MULTI-FACTOR HIGHLIGHTS...</span>
							{:else}
								<Sparkles size={15} />
								<span>DISCOVER 3 NON-DUPLICATE SHORTS</span>
							{/if}
						</button>
					</div>

					<!-- Shorts Candidate Cards -->
					<div class="results-scroll-container">
						{#if editor.generatedShorts.length > 0}
							<div class="shorts-grid">
								{#each editor.generatedShorts as shortItem}
									<div class="short-card">
										<div class="card-top-bar">
											<span class="short-idx-badge">SHORT #{shortItem.short_index}</span>
											<div class="score-pills">
												<span class="pill-score engagement" title="Engagement Rating">
													<Flame size={11} />
													{shortItem.candidate.engagement_score}
												</span>
												<span class="pill-score duration">
													<Clock size={11} />
													{shortItem.candidate.duration_seconds}s
												</span>
											</div>
										</div>

										<h3 class="short-hook-title">"{shortItem.candidate.suggested_hook}..."</h3>
										<p class="transcript-excerpt">"{shortItem.candidate.transcript_excerpt}"</p>

										<div class="meta-row">
											<span class="meta-tag">Words: {shortItem.candidate.word_count}</span>
											<span class="meta-tag">Pacing: {shortItem.candidate.words_per_second} w/s</span>
											<span class="meta-tag">Motion: {shortItem.candidate.average_motion_score}</span>
											<span class="meta-tag timecode">{formatSec(shortItem.candidate.start_seconds)} → {formatSec(shortItem.candidate.end_seconds)}</span>
										</div>

										<p class="explanation-text">{shortItem.candidate.explanation}</p>

										{#if shortItem.candidate.scoring_breakdown}
											<div class="p-2.5 my-2 rounded bg-[#121216] border border-[#27272A] text-[11px] font-mono grid grid-cols-3 gap-1.5 text-center">
												<div>
													<span class="text-[#71717A] text-[9px] block">DENSITY</span>
													<span class="text-white font-bold">{shortItem.candidate.scoring_breakdown.speech_density_score}</span>
												</div>
												<div>
													<span class="text-[#71717A] text-[9px] block">HOOK</span>
													<span class="text-[#D4FF00] font-bold">{shortItem.candidate.scoring_breakdown.hook_quality_score}</span>
												</div>
												<div>
													<span class="text-[#71717A] text-[9px] block">CLEANLINESS</span>
													<span class="text-white font-bold">{shortItem.candidate.scoring_breakdown.sentence_cleanliness_score}</span>
												</div>
											</div>
										{/if}

										{#if shortItem.candidate.broll_suggestions && shortItem.candidate.broll_suggestions.length > 0}
											<div class="broll-indicator text-[11px] font-mono text-[#D4FF00] flex items-center gap-1.5 py-1">
												<Film size={12} />
												<span>{shortItem.candidate.broll_suggestions.length} Contextual B-Roll suggestions ready</span>
											</div>
										{/if}

										<div class="card-actions">
											<button
												type="button"
												class="secondary-btn"
												onclick={() => {
													editor.activeEditPlan = shortItem.edit_plan;
													editor.closeWorkflowsModal();
													editor.openAiPanel();
												}}
											>
												Inspect Edit Plan
											</button>
											<button
												type="button"
												class="apply-btn"
												onclick={() => editor.materializeShortAsSequence(
													shortItem.candidate.candidate_id,
													`Short #${shortItem.short_index}: ${shortItem.candidate.suggested_hook.slice(0, 24)}`,
													shortsAspectRatio,
													true
												)}
											>
												Spawn Independent Project
											</button>
										</div>
									</div>
								{/each}
							</div>
						{:else if !editor.isGeneratingShorts}
							<div class="empty-state">
								<Sparkles size={28} />
								<p>Configure parameters above and click "Discover 3 Non-Duplicate Shorts".</p>
								<span class="hint">The discovery engine evaluates transcript velocity, provocative questions, visual motion scores, and sentence boundaries.</span>
							</div>
						{/if}
					</div>
				</div>
			{/if}

			<!-- Tab 2: Remove Silence -->
			{#if editor.activeWorkflowTab === 'silence'}
				<div class="tab-content">
					<div class="controls-panel">
						<div class="control-row">
							<div class="control-col slider-col">
								<label for="silence-thresh">Silence Pause Threshold: <strong>{silenceThreshold.toFixed(1)}s</strong></label>
								<input
									id="silence-thresh"
									type="range"
									min="0.3"
									max="2.0"
									step="0.1"
									bind:value={silenceThreshold}
								/>
							</div>
							<div class="control-col slider-col">
								<label for="silence-pad">Natural Breath Padding: <strong>{silencePadding}ms</strong></label>
								<input
									id="silence-pad"
									type="range"
									min="50"
									max="250"
									step="10"
									bind:value={silencePadding}
								/>
							</div>
						</div>

						<button
							type="button"
							class="primary-action-btn"
							disabled={editor.isDetectingSilence}
							onclick={() => editor.runSilenceDetection(silenceThreshold, silencePadding)}
						>
							{#if editor.isDetectingSilence}
								<RefreshCw size={15} class="spin-icon" />
								<span>ANALYZING WORD-LEVEL TIMESTAMPS...</span>
							{:else}
								<Scissors size={15} />
								<span>DETECT DEAD AIR & PAUSES</span>
							{/if}
						</button>
					</div>

					<div class="results-scroll-container">
						{#if editor.silenceDetectionResult}
							<div class="summary-metrics-bar">
								<div class="metric-item">
									<span class="metric-label">INITIAL TIMELINE</span>
									<span class="metric-value">{editor.silenceDetectionResult.initial_duration_seconds}s</span>
								</div>
								<ArrowRight size={18} class="arrow-divider" />
								<div class="metric-item highlight">
									<span class="metric-label">PROJECTED TIMELINE</span>
									<span class="metric-value">{editor.silenceDetectionResult.projected_duration_seconds}s</span>
								</div>
								<div class="metric-item saved">
									<span class="metric-label">TIME SAVED</span>
									<span class="metric-value">-{editor.silenceDetectionResult.total_silence_seconds}s</span>
								</div>
								<div class="metric-item">
									<span class="metric-label">PAUSES FOUND</span>
									<span class="metric-value">{editor.silenceDetectionResult.intervals_count}</span>
								</div>
							</div>

							{#if editor.silenceDetectionResult.intervals.length > 0}
								<div class="intervals-table-container">
									<table class="intervals-table">
										<thead>
											<tr>
												<th>#</th>
												<th>START</th>
												<th>END</th>
												<th>DEAD AIR</th>
												<th>SURROUNDING SPOKEN DIALOGUE</th>
											</tr>
										</thead>
										<tbody>
											{#each editor.silenceDetectionResult.intervals as inv, idx}
												<tr>
													<td>{idx + 1}</td>
													<td>{formatSec(inv.start_seconds)}</td>
													<td>{formatSec(inv.end_seconds)}</td>
													<td class="dur-cell">{inv.duration_seconds.toFixed(2)}s</td>
													<td class="dialogue-context">
														<span class="word-chip">{inv.preceding_word || '[START]'}</span>
														<span class="gap-line">... {inv.duration_seconds.toFixed(2)}s pause ...</span>
														<span class="word-chip">{inv.next_word || '[END]'}</span>
													</td>
												</tr>
											{/each}
										</tbody>
									</table>
								</div>

								{#if editor.silenceDetectionResult.proposed_plan}
									<div class="apply-bar">
										<p class="apply-hint">Trims silent intervals while preserving natural ~{silencePadding}ms breathing rhythm.</p>
										<button
											type="button"
											class="apply-btn"
											onclick={() => {
												if (editor.silenceDetectionResult?.proposed_plan) {
													editor.activeEditPlan = editor.silenceDetectionResult.proposed_plan;
													editor.closeWorkflowsModal();
													editor.openAiPanel();
												}
											}}
										>
											Review & Apply Non-Destructive Cuts
										</button>
									</div>
								{/if}
							{:else}
								<div class="empty-state">
									<CheckCircle2 size={24} class="check-icon" />
									<p>No pauses exceeding {silenceThreshold.toFixed(1)}s were found. Speech pacing is already tight!</p>
								</div>
							{/if}
						{:else if !editor.isDetectingSilence}
							<div class="empty-state">
								<Scissors size={28} />
								<p>Click "Detect Dead Air & Pauses" to inspect speech intervals and remove dead air.</p>
							</div>
						{/if}
					</div>
				</div>
			{/if}

			<!-- Tab 3: Hook Optimizer -->
			{#if editor.activeWorkflowTab === 'hooks'}
				<div class="tab-content">
					<div class="controls-panel">
						<div class="control-row">
							<div class="control-col slider-col">
								<label for="hook-win">Opening Assessment Window: <strong>{hookWindow.toFixed(0)}s</strong></label>
								<input
									id="hook-win"
									type="range"
									min="10"
									max="30"
									step="5"
									bind:value={hookWindow}
								/>
							</div>
						</div>

						<button
							type="button"
							class="primary-action-btn"
							disabled={editor.isEvaluatingHooks}
							onclick={() => editor.runHookEvaluation(hookWindow)}
						>
							{#if editor.isEvaluatingHooks}
								<RefreshCw size={15} class="spin-icon" />
								<span>ANALYZING OPENING ENGAGEMENT...</span>
							{:else}
								<Anchor size={15} />
								<span>EVALUATE OPENING & CRAFT HOOK VARIATIONS</span>
							{/if}
						</button>
					</div>

					<div class="results-scroll-container">
						{#if editor.hookEvaluationResult}
							<div class="assessment-card">
								<span class="assessment-label">CURRENT OPENING ANALYSIS</span>
								<p class="assessment-opening">"{editor.hookEvaluationResult.original_opening_text}"</p>
								<p class="assessment-text">{editor.hookEvaluationResult.original_assessment}</p>
							</div>

							<div class="hooks-grid">
								{#each editor.hookEvaluationResult.hook_alternatives as hookAlt}
									<div class="hook-card">
										<div class="hook-card-header">
											<h4>{hookAlt.title}</h4>
											<span class="hook-badge">{hookAlt.hook_duration_seconds}s Hook</span>
										</div>
										<p class="hook-quote">"{hookAlt.hook_text}"</p>
										<p class="hook-rationale">{hookAlt.rationale}</p>
										<div class="hook-card-actions">
											<button
												type="button"
												class="apply-btn"
												onclick={() => {
													editor.activeEditPlan = hookAlt.edit_plan;
													editor.closeWorkflowsModal();
													editor.openAiPanel();
												}}
											>
												Inspect & Apply Hook Plan
											</button>
										</div>
									</div>
								{/each}
							</div>
						{:else if !editor.isEvaluatingHooks}
							<div class="empty-state">
								<Anchor size={28} />
								<p>Click "Evaluate Opening" to generate Cold Open, Question, and Zero-Fluff hook alternatives.</p>
							</div>
						{/if}
					</div>
				</div>
			{/if}

			<!-- Tab 4: Contextual B-Roll & Creative Intelligence (Phase 2J.4) -->
			{#if editor.activeWorkflowTab === 'broll'}
				<div class="tab-content">
					<!-- Sub-tab Selector -->
					<div class="subtab-pills-bar">
						<button
							type="button"
							class="subtab-pill"
							class:active={editor.brollSubTab === 'suggestions'}
							onclick={() => editor.brollSubTab = 'suggestions'}
						>
							<Sparkles size={14} />
							<span>Contextual Recommendations</span>
						</button>
						<button
							type="button"
							class="subtab-pill"
							class:active={editor.brollSubTab === 'coverage'}
							onclick={() => {
								editor.brollSubTab = 'coverage';
								if (!editor.coverageReport && !editor.isAnalyzingCoverage) {
									editor.runCoverageAnalysis(coverageThreshold);
								}
							}}
						>
							<Layers size={14} />
							<span>Coverage & Pacing Analyzer</span>
						</button>
					</div>

					<!-- Subtab 1: Recommendations -->
					{#if editor.brollSubTab === 'suggestions'}
						<div class="controls-panel">
							<div class="control-row">
								<div class="control-col">
									<label for="broll-topic-input">Dialogue Topic Filter (Optional):</label>
									<input
										id="broll-topic-input"
										type="text"
										class="filter-input"
										placeholder="e.g. neural network, GPU, code, architecture"
										bind:value={brollTopicQuery}
									/>
								</div>
								<div class="control-col slider-col">
									<label for="broll-max-dur">Target Cutaway Length: <strong>{brollMaxDuration.toFixed(1)}s</strong></label>
									<input
										id="broll-max-dur"
										type="range"
										min="1.5"
										max="8.0"
										step="0.5"
										bind:value={brollMaxDuration}
									/>
								</div>
								<div class="control-col checkbox-col">
									<label class="checkbox-label">
										<input type="checkbox" bind:checked={brollIncludeLibrary} />
										<span>Search Across Library Assets</span>
									</label>
								</div>
							</div>

							<button
								type="button"
								class="primary-action-btn"
								disabled={editor.isFindingBRoll}
								onclick={() => editor.runBRollSuggestion({
									maxSuggestions: 6,
									minDuration: brollMinDuration,
									maxDuration: brollMaxDuration,
									topicFilter: brollTopicQuery.trim() || undefined,
									includeUserLibrary: brollIncludeLibrary
								})}
							>
								{#if editor.isFindingBRoll}
									<RefreshCw size={15} class="spin-icon" />
									<span>ANALYZING DIALOGUE CONCEPTS & SCENE MOTION...</span>
								{:else}
									<Film size={15} />
									<span>DISCOVER CONTEXTUAL B-ROLL CUTAWAYS</span>
								{/if}
							</button>
						</div>

						<div class="results-scroll-container">
							{#if editor.brollSuggestions.length > 0}
								<div class="broll-grid">
									{#each editor.brollSuggestions as broll}
										<div class="broll-card">
											<div class="broll-thumb-container">
												{#if broll.thumbnail_uri}
													<img src={broll.thumbnail_uri} alt={broll.visual_description} class="broll-thumb" />
												{:else}
													<div class="broll-thumb-placeholder">
														<Film size={24} />
													</div>
												{/if}
												<span class="evidence-pill evidence-{broll.evidence_type || 'heuristic'}">
													{broll.evidence_type === 'neural_embedding' ? '🧠 Neural Vector' :
													 broll.evidence_type === 'semantic_concept' ? '💡 Semantic Concept' :
													 broll.evidence_type === 'visual_tag_match' ? '🏷️ Visual Tag' :
													 broll.evidence_type === 'aligned_dialogue' ? '💬 Aligned Speech' : '⚡ Motion Heuristic'}
												</span>
											</div>

											<div class="broll-info">
												<div class="broll-header-row">
													<div class="topic-tag-group">
														<span class="broll-topic-badge">Matched: "{broll.topic_matched}"</span>
														{#if broll.source_asset_name}
															<span class="source-asset-pill">{broll.source_asset_name}</span>
														{/if}
													</div>
													<div class="score-badge-highlight">
														<Flame size={12} />
														<span>{broll.score}% Match</span>
													</div>
												</div>

												<p class="broll-desc">{broll.visual_description}</p>
												<p class="broll-expl">{broll.relevance_explanation}</p>

												{#if broll.scoring_breakdown}
													<div class="breakdown-grid">
														<div class="breakdown-item">
															<span class="breakdown-k">Semantic</span>
															<span class="breakdown-v">{broll.scoring_breakdown.semantic_relevance_score}%</span>
														</div>
														<div class="breakdown-item">
															<span class="breakdown-k">Action</span>
															<span class="breakdown-v">{broll.scoring_breakdown.action_concept_score}%</span>
														</div>
														<div class="breakdown-item">
															<span class="breakdown-k">Motion</span>
															<span class="breakdown-v">{broll.scoring_breakdown.visual_motion_score}%</span>
														</div>
														<div class="breakdown-item">
															<span class="breakdown-k">Pacing</span>
															<span class="breakdown-v">{broll.scoring_breakdown.shot_pacing_score}%</span>
														</div>
														<div class="breakdown-item">
															<span class="breakdown-k">Freshness</span>
															<span class="breakdown-v">{broll.scoring_breakdown.freshness_score}%</span>
														</div>
													</div>
												{/if}

												{#if broll.known_limitations}
													<p class="broll-limitations">⚠️ {broll.known_limitations}</p>
												{/if}

												<div class="broll-actions">
													<div class="tc-meta">
														<span class="broll-tc">Overlay at: {formatSec(broll.target_timeline_start_seconds)}</span>
														<span class="broll-dur-tag">Duration: {broll.target_duration_seconds}s</span>
													</div>
													<button
														type="button"
														class="apply-btn"
														onclick={() => editor.applyBRollItem(broll)}
													>
														Insert onto Track V2
													</button>
												</div>
											</div>
										</div>
									{/each}
								</div>
							{:else if !editor.isFindingBRoll}
								<div class="empty-state">
									<Film size={28} />
									<p>Scan your project and library footage to discover contextual B-roll cutaways.</p>
									<span class="hint">Correlates spoken dialogue concepts, actions, and entities with visual scenes without keyword hallucination.</span>
								</div>
							{/if}
						</div>
					{/if}

					<!-- Subtab 2: Coverage Analyzer -->
					{#if editor.brollSubTab === 'coverage'}
						<div class="controls-panel">
							<div class="control-row">
								<div class="control-col slider-col">
									<label for="cov-threshold">Talking-Head Fatigue Threshold: <strong>{coverageThreshold.toFixed(1)}s</strong></label>
									<input
										id="cov-threshold"
										type="range"
										min="4.0"
										max="15.0"
										step="0.5"
										bind:value={coverageThreshold}
									/>
									<span class="input-subhint">Flags uninterrupted single-angle talking heads exceeding this duration.</span>
								</div>
								<div class="control-col">
									<button
										type="button"
										class="primary-action-btn"
										disabled={editor.isAnalyzingCoverage}
										onclick={() => editor.runCoverageAnalysis(coverageThreshold)}
									>
										{#if editor.isAnalyzingCoverage}
											<RefreshCw size={15} class="spin-icon" />
											<span>ANALYZING TIMELINE TRACK PACING...</span>
										{:else}
											<Layers size={15} />
											<span>ANALYZE B-ROLL COVERAGE</span>
										{/if}
									</button>
								</div>
							</div>
						</div>

						<div class="results-scroll-container">
							{#if editor.coverageReport}
								<!-- Metrics Bar -->
								<div class="summary-metrics-bar">
									<div class="metric-item highlight">
										<span class="metric-label">VISUAL DIVERSITY</span>
										<span class="metric-value">{editor.coverageReport.visual_diversity_score}/100</span>
									</div>
									<div class="metric-item">
										<span class="metric-label">B-ROLL COVERAGE</span>
										<span class="metric-value">{editor.coverageReport.broll_coverage_percentage}%</span>
									</div>
									<div class="metric-item {editor.coverageReport.talking_head_longest_stretch_seconds > 10 ? 'saved' : ''}">
										<span class="metric-label">LONGEST TALKING HEAD</span>
										<span class="metric-value">{editor.coverageReport.talking_head_longest_stretch_seconds}s</span>
									</div>
									<div class="metric-item">
										<span class="metric-label">PACING GAPS</span>
										<span class="metric-value">{editor.coverageReport.total_gaps_count}</span>
									</div>
								</div>

								<div class="assessment-card">
									<span class="assessment-label">EDITORIAL PACING ASSESSMENT</span>
									<p class="assessment-text">{editor.coverageReport.overall_pacing_assessment}</p>
								</div>

								{#if editor.coverageReport.gaps.length > 0}
									<div class="gap-batch-banner">
										<div class="gap-banner-text">
											<strong>{editor.coverageReport.gaps.length} Pacing Gaps Found</strong>
											<span>Recommended cutaways are ready for automatic insertion onto Track V2.</span>
										</div>
										<button
											type="button"
											class="batch-fill-btn"
											disabled={editor.isBatchApplyingBRoll}
											onclick={() => editor.applyAllCoverageGaps()}
										>
											{#if editor.isBatchApplyingBRoll}
												<RefreshCw size={14} class="spin-icon" />
												<span>APPLYING B-ROLL OVERLAYS...</span>
											{:else}
												<Sparkles size={14} />
												<span>Auto-Fill All Gaps on Track V2</span>
											{/if}
										</button>
									</div>

									<div class="gaps-list">
										{#each editor.coverageReport.gaps as gap, gIdx}
											<div class="gap-card gap-urgency-{gap.urgency}">
												<div class="gap-header">
													<div class="gap-title-box">
														<span class="gap-index">GAP #{gIdx + 1}</span>
														<span class="gap-range">{formatSec(gap.timeline_start_seconds)} → {formatSec(gap.timeline_end_seconds)} ({gap.duration_seconds}s)</span>
													</div>
													<span class="urgency-pill urgency-{gap.urgency}">
														{gap.urgency === 'high' ? '⚠️ High Fatigue' : 'Notice'}
													</span>
												</div>

												<p class="gap-spoken">"{gap.spoken_text}"</p>
												<p class="gap-action-hint">{gap.suggested_action}</p>

												{#if gap.recommended_suggestion}
													<div class="gap-recommendation-box">
														<div class="gap-rec-left">
															{#if gap.recommended_suggestion.thumbnail_uri}
																<img src={gap.recommended_suggestion.thumbnail_uri} alt={gap.recommended_suggestion.visual_description} class="gap-rec-thumb" />
															{:else}
																<div class="gap-rec-thumb placeholder">
																	<Film size={18} />
																</div>
															{/if}
															<div class="gap-rec-text">
																<span class="gap-rec-title">Proposed Cutaway: {gap.recommended_suggestion.topic_matched}</span>
																<span class="gap-rec-desc">{gap.recommended_suggestion.visual_description}</span>
															</div>
														</div>
														<button
															type="button"
															class="apply-btn gap-apply-btn"
															onclick={() => {
																if (gap.recommended_suggestion) {
																	editor.applyBRollItem(gap.recommended_suggestion);
																}
															}}
														>
															Apply Cutaway
														</button>
													</div>
												{/if}
											</div>
										{/each}
									</div>
								{:else}
									<div class="empty-state">
										<CheckCircle2 size={32} class="success-icon" />
										<p>Zero visual fatigue gaps detected! Your sequence maintains high visual pacing.</p>
									</div>
								{/if}
							{:else if !editor.isAnalyzingCoverage}
								<div class="empty-state">
									<Layers size={28} />
									<p>Click "Analyze B-Roll Coverage" to detect talking-head stretches and pacing fatigue.</p>
								</div>
							{/if}
						</div>
					{/if}
				</div>
			{/if}

			<!-- Tab 5: Export Master -->
			{#if editor.activeWorkflowTab === 'export'}
				<div class="tab-content">
					<div class="controls-panel">
						<div class="control-row">
							<div class="control-col">
								<label for="export-preset-select">Delivery Preset:</label>
								<div class="pill-group" id="export-preset-select">
									<button
										type="button"
										class="pill-choice"
										class:active={exportPreset === '9:16_vertical'}
										onclick={() => exportPreset = '9:16_vertical'}
									>
										9:16 Vertical (Shorts/Reels)
									</button>
									<button
										type="button"
										class="pill-choice"
										class:active={exportPreset === '1:1_square'}
										onclick={() => exportPreset = '1:1_square'}
									>
										1:1 Square Feed
									</button>
									<button
										type="button"
										class="pill-choice"
										class:active={exportPreset === '16:9_landscape'}
										onclick={() => exportPreset = '16:9_landscape'}
									>
										16:9 Cinema Landscape
									</button>
								</div>
							</div>

							<div class="control-col">
								<label for="export-qual-select">Render Quality:</label>
								<div class="pill-group" id="export-qual-select">
									<button
										type="button"
										class="pill-choice"
										class:active={exportQuality === 'preview'}
										onclick={() => exportQuality = 'preview'}
									>
										Preview Draft (Fast)
									</button>
									<button
										type="button"
										class="pill-choice"
										class:active={exportQuality === 'final_master'}
										onclick={() => exportQuality = 'final_master'}
									>
										Final Master (1080p CRF 20)
									</button>
								</div>
							</div>

							<div class="control-col checkbox-col">
								<label class="checkbox-label">
									<input type="checkbox" bind:checked={exportBurnCaptions} />
									<span>Burn Subtitles via ASS</span>
								</label>
							</div>
						</div>

						<button
							type="button"
							class="primary-action-btn"
							disabled={editor.isExportingWorkflow}
							onclick={() => editor.triggerWorkflowExport(exportPreset, exportQuality, exportBurnCaptions)}
						>
							{#if editor.isExportingWorkflow}
								<RefreshCw size={15} class="spin-icon" />
								<span>DISPATCHING FFMPEG EXPORT JOB...</span>
							{:else}
								<Download size={15} />
								<span>START FFMPEG RENDER PIPELINE</span>
							{/if}
						</button>
					</div>

					<div class="results-scroll-container">
						{#if editor.activeExportJob}
							<div class="export-status-card">
								<div class="export-status-header">
									<div class="export-status-indicator" class:completed={editor.activeExportJob.status === 'completed'}>
										<CheckCircle2 size={16} />
										<span>Status: {editor.activeExportJob.status.toUpperCase()}</span>
									</div>
									<span class="export-res-badge">{editor.activeExportJob.target_resolution}</span>
								</div>

								<p class="export-msg">{editor.activeExportJob.message}</p>

								{#if editor.activeExportJob.status === 'completed'}
									<div class="export-ready-box">
										<p>Your video has rendered successfully.</p>
										<a
											href={buildBackendUrl(editor.activeExportJob.output_uri || '')}
											target="_blank"
											download
											class="download-ready-btn"
										>
											<Download size={15} />
											<span>Download Master MP4</span>
										</a>
									</div>
								{/if}
							</div>
						{:else}
							<div class="empty-state">
								<Download size={28} />
								<p>Configure export presets above and click "Start FFmpeg Render Pipeline".</p>
								<span class="hint">Executes hardware-accelerated NVENC or libx264 software rendering with audio synchronization.</span>
							</div>
						{/if}
					</div>
				</div>
			{/if}
		</div>
	</div>
{/if}

<style>
	.modal-backdrop {
		position: fixed;
		inset: 0;
		background: rgba(0, 0, 0, 0.85);
		backdrop-filter: blur(8px);
		z-index: 1000;
		display: flex;
		align-items: center;
		justify-content: center;
		padding: 24px;
	}

	.backdrop-dismiss {
		position: absolute;
		inset: 0;
		background: transparent;
		border: none;
		padding: 0;
		margin: 0;
		cursor: default;
	}

	.modal-card {
		position: relative;
		z-index: 1;
		background: #0d0d14;
		border: 1px solid rgba(255, 255, 255, 0.12);
		border-radius: 12px;
		width: 100%;
		max-width: 960px;
		max-height: 85vh;
		display: flex;
		flex-direction: column;
		box-shadow: 0 24px 64px rgba(0, 0, 0, 0.8);
		overflow: hidden;
	}

	.modal-header {
		display: flex;
		justify-content: space-between;
		align-items: center;
		padding: 16px 20px;
		border-bottom: 1px solid rgba(255, 255, 255, 0.08);
		background: #12121b;
	}

	.header-title-group {
		display: flex;
		align-items: center;
		gap: 12px;
	}

	.badge-icon {
		width: 32px;
		height: 32px;
		border-radius: 8px;
		background: rgba(204, 255, 0, 0.15);
		color: #ccff00;
		display: flex;
		align-items: center;
		justify-content: center;
	}

	.modal-header h2 {
		margin: 0;
		font-size: 14px;
		font-weight: 700;
		letter-spacing: 0.08em;
		color: #ffffff;
	}

	.subtitle {
		margin: 2px 0 0 0;
		font-size: 11px;
		color: rgba(255, 255, 255, 0.5);
	}

	.close-btn {
		background: none;
		border: none;
		color: rgba(255, 255, 255, 0.6);
		cursor: pointer;
		padding: 6px;
		border-radius: 6px;
	}

	.close-btn:hover {
		color: #ffffff;
		background: rgba(255, 255, 255, 0.08);
	}

	.workflow-tabs {
		display: flex;
		background: #08080d;
		border-bottom: 1px solid rgba(255, 255, 255, 0.08);
		padding: 0 16px;
		gap: 8px;
		overflow-x: auto;
	}

	.tab-btn {
		display: flex;
		align-items: center;
		gap: 8px;
		padding: 12px 14px;
		background: none;
		border: none;
		border-bottom: 2px solid transparent;
		color: rgba(255, 255, 255, 0.6);
		font-size: 11px;
		font-weight: 600;
		letter-spacing: 0.06em;
		cursor: pointer;
		transition: all 0.15s ease;
		white-space: nowrap;
	}

	.tab-btn:hover {
		color: #ffffff;
	}

	.tab-btn.active {
		color: #ccff00;
		border-bottom-color: #ccff00;
		background: rgba(204, 255, 0, 0.04);
	}

	.error-banner {
		display: flex;
		align-items: center;
		gap: 8px;
		background: rgba(255, 68, 68, 0.15);
		border-bottom: 1px solid rgba(255, 68, 68, 0.3);
		color: #ff6666;
		padding: 10px 20px;
		font-size: 12px;
	}

	.tab-content {
		flex: 1;
		display: flex;
		flex-direction: column;
		overflow: hidden;
	}

	.controls-panel {
		padding: 16px 20px;
		background: #0d0d16;
		border-bottom: 1px solid rgba(255, 255, 255, 0.06);
		display: flex;
		flex-direction: column;
		gap: 14px;
	}

	.control-row {
		display: flex;
		align-items: center;
		gap: 20px;
		flex-wrap: wrap;
	}

	.control-col {
		display: flex;
		flex-direction: column;
		gap: 6px;
	}

	.control-col label {
		font-size: 11px;
		color: rgba(255, 255, 255, 0.6);
	}

	.control-col.slider-col {
		flex: 1;
		min-width: 220px;
	}

	.control-col input[type='range'] {
		accent-color: #ccff00;
		cursor: pointer;
	}

	.pill-group {
		display: flex;
		gap: 6px;
	}

	.pill-choice {
		background: #171724;
		border: 1px solid rgba(255, 255, 255, 0.1);
		color: rgba(255, 255, 255, 0.7);
		border-radius: 6px;
		padding: 6px 12px;
		font-size: 11px;
		font-weight: 600;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.pill-choice:hover {
		border-color: rgba(255, 255, 255, 0.25);
		color: #ffffff;
	}

	.pill-choice.active {
		background: rgba(204, 255, 0, 0.15);
		border-color: #ccff00;
		color: #ccff00;
	}

	.checkbox-col {
		justify-content: flex-end;
	}

	.checkbox-label {
		display: flex;
		align-items: center;
		gap: 8px;
		font-size: 11px;
		color: rgba(255, 255, 255, 0.8);
		cursor: pointer;
	}

	.checkbox-label input {
		accent-color: #ccff00;
	}

	.primary-action-btn {
		display: flex;
		align-items: center;
		justify-content: center;
		gap: 8px;
		background: #ccff00;
		color: #000000;
		border: none;
		border-radius: 8px;
		padding: 10px 16px;
		font-size: 12px;
		font-weight: 700;
		letter-spacing: 0.05em;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.primary-action-btn:hover:not(:disabled) {
		background: #ddff33;
		box-shadow: 0 0 16px rgba(204, 255, 0, 0.4);
	}

	.primary-action-btn:disabled {
		opacity: 0.6;
		cursor: not-allowed;
	}

	.results-scroll-container {
		flex: 1;
		overflow-y: auto;
		padding: 20px;
	}

	/* Shorts Grid */
	.shorts-grid {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
		gap: 16px;
	}

	.short-card {
		background: #12121d;
		border: 1px solid rgba(255, 255, 255, 0.08);
		border-radius: 10px;
		padding: 16px;
		display: flex;
		flex-direction: column;
		gap: 10px;
		transition: border-color 0.15s ease;
	}

	.short-card:hover {
		border-color: rgba(204, 255, 0, 0.3);
	}

	.card-top-bar {
		display: flex;
		justify-content: space-between;
		align-items: center;
	}

	.short-idx-badge {
		font-size: 10px;
		font-weight: 700;
		color: #ccff00;
		background: rgba(204, 255, 0, 0.12);
		padding: 3px 8px;
		border-radius: 4px;
	}

	.score-pills {
		display: flex;
		gap: 6px;
	}

	.pill-score {
		display: flex;
		align-items: center;
		gap: 4px;
		font-size: 10px;
		font-weight: 600;
		padding: 2px 6px;
		border-radius: 4px;
		background: rgba(255, 255, 255, 0.06);
		color: rgba(255, 255, 255, 0.8);
	}

	.pill-score.engagement {
		color: #ffaa33;
		background: rgba(255, 170, 51, 0.12);
	}

	.short-hook-title {
		margin: 0;
		font-size: 13px;
		font-weight: 700;
		color: #ffffff;
		line-height: 1.3;
	}

	.transcript-excerpt {
		margin: 0;
		font-size: 11px;
		color: rgba(255, 255, 255, 0.6);
		line-height: 1.4;
		max-height: 48px;
		overflow: hidden;
		text-overflow: ellipsis;
	}

	.meta-row {
		display: flex;
		flex-wrap: wrap;
		gap: 6px;
	}

	.meta-tag {
		font-size: 10px;
		color: rgba(255, 255, 255, 0.5);
		background: rgba(255, 255, 255, 0.04);
		padding: 2px 6px;
		border-radius: 4px;
	}

	.meta-tag.timecode {
		color: #ccff00;
		background: rgba(204, 255, 0, 0.08);
	}

	.explanation-text {
		margin: 0;
		font-size: 10px;
		color: rgba(255, 255, 255, 0.45);
		line-height: 1.3;
	}

	.card-actions {
		display: flex;
		gap: 8px;
		margin-top: auto;
		padding-top: 8px;
	}

	.secondary-btn {
		flex: 1;
		background: rgba(255, 255, 255, 0.06);
		border: 1px solid rgba(255, 255, 255, 0.1);
		color: rgba(255, 255, 255, 0.8);
		border-radius: 6px;
		padding: 7px;
		font-size: 11px;
		font-weight: 600;
		cursor: pointer;
	}

	.secondary-btn:hover {
		background: rgba(255, 255, 255, 0.12);
		color: #ffffff;
	}

	.apply-btn {
		flex: 1;
		background: #ccff00;
		border: none;
		color: #000000;
		border-radius: 6px;
		padding: 7px;
		font-size: 11px;
		font-weight: 700;
		cursor: pointer;
		transition: background 0.15s ease;
	}

	.apply-btn:hover {
		background: #ddff33;
	}

	/* Silence Metric Bar */
	.summary-metrics-bar {
		display: flex;
		align-items: center;
		justify-content: space-around;
		background: #13131f;
		border: 1px solid rgba(255, 255, 255, 0.08);
		border-radius: 8px;
		padding: 14px;
		margin-bottom: 16px;
	}

	.metric-item {
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 4px;
	}

	.metric-label {
		font-size: 10px;
		font-weight: 600;
		color: rgba(255, 255, 255, 0.5);
	}

	.metric-value {
		font-size: 16px;
		font-weight: 700;
		color: #ffffff;
	}

	.metric-item.highlight .metric-value {
		color: #ccff00;
	}

	.metric-item.saved .metric-value {
		color: #44dd88;
	}

	.intervals-table-container {
		border: 1px solid rgba(255, 255, 255, 0.08);
		border-radius: 8px;
		overflow: hidden;
		margin-bottom: 16px;
	}

	.intervals-table {
		width: 100%;
		border-collapse: collapse;
		font-size: 11px;
	}

	.intervals-table th {
		background: #171724;
		padding: 8px 12px;
		text-align: left;
		color: rgba(255, 255, 255, 0.6);
		font-weight: 600;
	}

	.intervals-table td {
		padding: 8px 12px;
		border-top: 1px solid rgba(255, 255, 255, 0.05);
		color: rgba(255, 255, 255, 0.8);
	}

	.dur-cell {
		color: #ff6666;
		font-weight: 600;
	}

	.dialogue-context {
		display: flex;
		align-items: center;
		gap: 8px;
	}

	.word-chip {
		background: rgba(255, 255, 255, 0.08);
		padding: 2px 6px;
		border-radius: 4px;
		font-weight: 600;
		color: #ffffff;
	}

	.gap-line {
		color: rgba(255, 68, 68, 0.8);
		font-style: italic;
	}

	.apply-bar {
		display: flex;
		align-items: center;
		justify-content: space-between;
		background: #13131f;
		border-radius: 8px;
		padding: 12px 16px;
	}

	.apply-hint {
		margin: 0;
		font-size: 11px;
		color: rgba(255, 255, 255, 0.6);
	}

	/* Hooks */
	.assessment-card {
		background: #141420;
		border: 1px solid rgba(255, 255, 255, 0.08);
		border-radius: 8px;
		padding: 14px;
		margin-bottom: 16px;
	}

	.assessment-label {
		font-size: 10px;
		font-weight: 700;
		color: #ccff00;
	}

	.assessment-opening {
		margin: 6px 0;
		font-size: 12px;
		font-style: italic;
		color: rgba(255, 255, 255, 0.8);
	}

	.assessment-text {
		margin: 0;
		font-size: 11px;
		color: rgba(255, 255, 255, 0.55);
	}

	.hooks-grid {
		display: flex;
		flex-direction: column;
		gap: 12px;
	}

	.hook-card {
		background: #12121d;
		border: 1px solid rgba(255, 255, 255, 0.08);
		border-radius: 8px;
		padding: 14px;
	}

	.hook-card-header {
		display: flex;
		justify-content: space-between;
		align-items: center;
		margin-bottom: 8px;
	}

	.hook-card-header h4 {
		margin: 0;
		font-size: 13px;
		font-weight: 700;
		color: #ffffff;
	}

	.hook-badge {
		font-size: 10px;
		font-weight: 600;
		color: #ccff00;
		background: rgba(204, 255, 0, 0.1);
		padding: 2px 6px;
		border-radius: 4px;
	}

	.hook-quote {
		margin: 0 0 6px 0;
		font-size: 12px;
		color: #ffffff;
		font-weight: 500;
	}

	.hook-rationale {
		margin: 0 0 10px 0;
		font-size: 11px;
		color: rgba(255, 255, 255, 0.5);
	}

	/* B-Roll (Phase 2J.4) */
	.subtab-pills-bar {
		display: flex;
		gap: 8px;
		background: #0e0e18;
		padding: 6px;
		border-radius: 8px;
		border: 1px solid rgba(255, 255, 255, 0.08);
		margin-bottom: 14px;
	}

	.subtab-pill {
		flex: 1;
		display: flex;
		align-items: center;
		justify-content: center;
		gap: 6px;
		background: transparent;
		border: none;
		color: rgba(255, 255, 255, 0.6);
		padding: 8px 12px;
		border-radius: 6px;
		font-size: 11px;
		font-weight: 600;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.subtab-pill.active {
		background: rgba(204, 255, 0, 0.12);
		color: #ccff00;
		font-weight: 700;
	}

	.filter-input {
		background: #0b0b12;
		border: 1px solid rgba(255, 255, 255, 0.12);
		border-radius: 6px;
		color: #ffffff;
		padding: 7px 10px;
		font-size: 11px;
		outline: none;
	}

	.filter-input:focus {
		border-color: #ccff00;
	}

	.input-subhint {
		font-size: 10px;
		color: rgba(255, 255, 255, 0.4);
		margin-top: 3px;
	}

	.broll-grid {
		display: flex;
		flex-direction: column;
		gap: 12px;
	}

	.broll-card {
		display: flex;
		gap: 14px;
		background: #12121d;
		border: 1px solid rgba(255, 255, 255, 0.08);
		border-radius: 8px;
		padding: 12px;
		transition: border-color 0.15s ease;
	}

	.broll-card:hover {
		border-color: rgba(204, 255, 0, 0.3);
	}

	.broll-thumb-container {
		position: relative;
		width: 140px;
		height: 85px;
		flex-shrink: 0;
	}

	.broll-thumb {
		width: 100%;
		height: 100%;
		object-fit: cover;
		border-radius: 6px;
		background: #050508;
	}

	.broll-thumb-placeholder {
		width: 100%;
		height: 100%;
		display: flex;
		align-items: center;
		justify-content: center;
		background: #181826;
		color: rgba(255, 255, 255, 0.3);
		border-radius: 6px;
	}

	.evidence-pill {
		position: absolute;
		bottom: 4px;
		left: 4px;
		font-size: 9px;
		font-weight: 700;
		padding: 2px 5px;
		border-radius: 4px;
		background: rgba(0, 0, 0, 0.75);
		color: #ffffff;
		backdrop-filter: blur(4px);
	}

	.evidence-neural_embedding { color: #88aaff; border: 1px solid rgba(136, 170, 255, 0.4); }
	.evidence-semantic_concept { color: #ffcc00; border: 1px solid rgba(255, 204, 0, 0.4); }
	.evidence-visual_tag_match { color: #44dd88; border: 1px solid rgba(68, 221, 136, 0.4); }
	.evidence-motion_heuristic { color: #ff88aa; border: 1px solid rgba(255, 136, 170, 0.4); }

	.broll-info {
		flex: 1;
		display: flex;
		flex-direction: column;
		gap: 6px;
	}

	.broll-header-row {
		display: flex;
		justify-content: space-between;
		align-items: center;
	}

	.topic-tag-group {
		display: flex;
		align-items: center;
		gap: 6px;
		flex-wrap: wrap;
	}

	.broll-topic-badge {
		font-size: 11px;
		font-weight: 700;
		color: #ccff00;
	}

	.source-asset-pill {
		font-size: 9px;
		padding: 1px 5px;
		border-radius: 3px;
		background: rgba(255, 255, 255, 0.08);
		color: rgba(255, 255, 255, 0.6);
	}

	.score-badge-highlight {
		display: flex;
		align-items: center;
		gap: 4px;
		font-size: 10px;
		font-weight: 700;
		color: #ffaa33;
		background: rgba(255, 170, 51, 0.12);
		padding: 2px 7px;
		border-radius: 4px;
	}

	.broll-desc {
		margin: 0;
		font-size: 11px;
		color: rgba(255, 255, 255, 0.85);
		line-height: 1.3;
	}

	.broll-expl {
		margin: 0;
		font-size: 10px;
		color: rgba(255, 255, 255, 0.5);
		line-height: 1.3;
	}

	.breakdown-grid {
		display: flex;
		gap: 6px;
		flex-wrap: wrap;
		background: rgba(255, 255, 255, 0.02);
		padding: 4px 8px;
		border-radius: 4px;
		border: 1px solid rgba(255, 255, 255, 0.05);
	}

	.breakdown-item {
		display: flex;
		gap: 4px;
		font-size: 9px;
	}

	.breakdown-k { color: rgba(255, 255, 255, 0.45); }
	.breakdown-v { color: #ffffff; font-weight: 600; }

	.broll-limitations {
		margin: 0;
		font-size: 9px;
		color: #ff9955;
		font-style: italic;
	}

	.broll-actions {
		display: flex;
		justify-content: space-between;
		align-items: center;
		margin-top: 4px;
		padding-top: 6px;
		border-top: 1px solid rgba(255, 255, 255, 0.06);
	}

	.tc-meta {
		display: flex;
		gap: 8px;
		align-items: center;
	}

	.broll-tc {
		font-size: 10px;
		color: #ccff00;
		font-weight: 600;
	}

	.broll-dur-tag {
		font-size: 10px;
		color: rgba(255, 255, 255, 0.5);
	}

	/* Coverage Analyzer Styles */
	.gap-batch-banner {
		display: flex;
		justify-content: space-between;
		align-items: center;
		background: rgba(204, 255, 0, 0.06);
		border: 1px solid rgba(204, 255, 0, 0.2);
		border-radius: 8px;
		padding: 12px 16px;
		margin-bottom: 14px;
	}

	.gap-banner-text {
		display: flex;
		flex-direction: column;
		gap: 2px;
	}

	.gap-banner-text strong {
		color: #ffffff;
		font-size: 12px;
	}

	.gap-banner-text span {
		color: rgba(255, 255, 255, 0.6);
		font-size: 11px;
	}

	.batch-fill-btn {
		display: flex;
		align-items: center;
		gap: 6px;
		background: #ccff00;
		border: none;
		color: #000000;
		border-radius: 6px;
		padding: 8px 14px;
		font-size: 11px;
		font-weight: 700;
		cursor: pointer;
		transition: background 0.15s ease;
	}

	.batch-fill-btn:hover {
		background: #ddff33;
	}

	.gaps-list {
		display: flex;
		flex-direction: column;
		gap: 12px;
	}

	.gap-card {
		background: #12121d;
		border: 1px solid rgba(255, 255, 255, 0.08);
		border-radius: 8px;
		padding: 12px 14px;
		display: flex;
		flex-direction: column;
		gap: 8px;
	}

	.gap-card.gap-urgency-high {
		border-left: 3px solid #ff5555;
	}

	.gap-header {
		display: flex;
		justify-content: space-between;
		align-items: center;
	}

	.gap-title-box {
		display: flex;
		align-items: center;
		gap: 8px;
	}

	.gap-index {
		font-size: 10px;
		font-weight: 700;
		color: rgba(255, 255, 255, 0.4);
	}

	.gap-range {
		font-size: 11px;
		font-weight: 600;
		color: #ccff00;
	}

	.urgency-pill {
		font-size: 9px;
		font-weight: 700;
		padding: 2px 6px;
		border-radius: 4px;
	}

	.urgency-high {
		background: rgba(255, 85, 85, 0.15);
		color: #ff5555;
	}

	.urgency-medium {
		background: rgba(255, 170, 51, 0.15);
		color: #ffaa33;
	}

	.gap-spoken {
		margin: 0;
		font-size: 11px;
		font-style: italic;
		color: rgba(255, 255, 255, 0.8);
		line-height: 1.3;
	}

	.gap-action-hint {
		margin: 0;
		font-size: 10px;
		color: rgba(255, 255, 255, 0.5);
	}

	.gap-recommendation-box {
		display: flex;
		justify-content: space-between;
		align-items: center;
		background: rgba(255, 255, 255, 0.03);
		border: 1px solid rgba(255, 255, 255, 0.06);
		border-radius: 6px;
		padding: 8px 10px;
	}

	.gap-rec-left {
		display: flex;
		align-items: center;
		gap: 10px;
	}

	.gap-rec-thumb {
		width: 50px;
		height: 32px;
		object-fit: cover;
		border-radius: 4px;
	}

	.gap-rec-thumb.placeholder {
		width: 50px;
		height: 32px;
		display: flex;
		align-items: center;
		justify-content: center;
		background: #1a1a28;
		color: rgba(255, 255, 255, 0.3);
		border-radius: 4px;
	}

	.gap-rec-text {
		display: flex;
		flex-direction: column;
		gap: 2px;
	}

	.gap-rec-title {
		font-size: 11px;
		font-weight: 600;
		color: #ffffff;
	}

	.gap-rec-desc {
		font-size: 10px;
		color: rgba(255, 255, 255, 0.45);
	}

	.gap-apply-btn {
		flex: 0 0 auto;
		padding: 5px 10px;
		font-size: 10px;
	}

	.success-icon {
		color: #44dd88;
		margin-bottom: 8px;
	}

	/* Export */
	.export-status-card {
		background: #131320;
		border: 1px solid rgba(255, 255, 255, 0.08);
		border-radius: 8px;
		padding: 18px;
		display: flex;
		flex-direction: column;
		gap: 12px;
	}

	.export-status-header {
		display: flex;
		justify-content: space-between;
		align-items: center;
	}

	.export-status-indicator {
		display: flex;
		align-items: center;
		gap: 6px;
		color: #ffaa33;
		font-size: 12px;
		font-weight: 700;
	}

	.export-status-indicator.completed {
		color: #44dd88;
	}

	.export-res-badge {
		font-size: 11px;
		color: rgba(255, 255, 255, 0.6);
		background: rgba(255, 255, 255, 0.06);
		padding: 3px 8px;
		border-radius: 4px;
	}

	.export-msg {
		margin: 0;
		font-size: 12px;
		color: rgba(255, 255, 255, 0.8);
	}

	.export-ready-box {
		background: rgba(68, 221, 136, 0.1);
		border: 1px solid rgba(68, 221, 136, 0.25);
		border-radius: 6px;
		padding: 12px;
		display: flex;
		justify-content: space-between;
		align-items: center;
	}

	.download-ready-btn {
		display: flex;
		align-items: center;
		gap: 6px;
		background: #44dd88;
		color: #000000;
		text-decoration: none;
		padding: 8px 14px;
		border-radius: 6px;
		font-size: 11px;
		font-weight: 700;
	}

	.empty-state {
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		gap: 8px;
		padding: 48px 20px;
		color: rgba(255, 255, 255, 0.4);
		text-align: center;
	}

	.empty-state p {
		margin: 0;
		font-size: 13px;
		color: rgba(255, 255, 255, 0.7);
	}

	.hint {
		font-size: 11px;
		color: rgba(255, 255, 255, 0.4);
	}

	:global(.spin-icon) {
		animation: spin 1s linear infinite;
	}

	@keyframes spin {
		from { transform: rotate(0deg); }
		to { transform: rotate(360deg); }
	}
</style>
