<script lang="ts">
	import { editor } from '$lib/stores/editorStore.svelte';
	import type { 
		CaptionStyleSettings, 
		CaptionAnimationPreset, 
		CaptionPlacementAlign,
		CaptionPresetTemplate 
	} from '$lib/types/editor';
	import { 
		AVAILABLE_FONTS, 
		COLOR_SWATCHES_TEXT, 
		COLOR_SWATCHES_HIGHLIGHT, 
		CAPTION_PRESET_TEMPLATES 
	} from '$lib/data/captionPresets';
	import { 
		Type, Sparkles, Sliders, Palette, Shield, 
		Check, Layers, Eye, AlignLeft, AlignCenter, AlignRight,
		Clock, Activity, Flame, ShieldCheck, HelpCircle
	} from 'lucide-svelte';

	const activeStyle = $derived(editor.captionStyle);

	// Words per group chunking options
	const chunkingOptions: Array<{ value: number; label: string; desc: string }> = [
		{ value: 1, label: '1 Word', desc: 'Rapid TikTok pulse' },
		{ value: 2, label: '2 Words', desc: 'Hormozi punch' },
		{ value: 3, label: '3 Words', desc: 'Balanced rhythm' },
		{ value: 4, label: '4 Words', desc: 'Social phrasing' },
		{ value: 6, label: '6 Words', desc: 'Documentary pace' },
		{ value: 0, label: 'Full Phrase', desc: 'Entire line' }
	];

	// Animation preset definitions
	const animationPresetsList: Array<{ id: CaptionAnimationPreset; label: string; desc: string }> = [
		{ id: 'word-highlight', label: 'Word Highlight', desc: 'Active word scales & shifts to acid lime glow' },
		{ id: 'kinetic-word', label: 'Kinetic Word Entrance', desc: 'Words spring onto canvas sequentially' },
		{ id: 'bold-emphasis', label: 'Bold Emphasis', desc: 'Solid filled badge box with inverted contrast' },
		{ id: 'clean-subtitles', label: 'Clean Subtitles', desc: 'Broadcast documentary frosted pill backdrop' },
		{ id: 'typewriter', label: 'Typewriter Reveal', desc: 'Monospace terminal reveal with blinking block cursor' }
	];

	function applyTemplate(template: CaptionPresetTemplate) {
		editor.applyCaptionPreset(template);
	}

	function setPlacement(y: number) {
		editor.captionStyle.positionY = y;
	}

	function setAlign(align: CaptionPlacementAlign) {
		editor.captionStyle.textAlign = align;
	}
</script>

<div class="caption-inspector-container" aria-label="Caption Typography Inspector">
	<!-- Section 0: Caption Preset Templates Carousel -->
	<div class="inspector-section">
		<div class="section-header">
			<Sparkles size={13} class="sec-icon" />
			<span class="sec-title">CURATED STYLE PRESETS</span>
		</div>

		<div class="presets-scroll-grid">
			{#each CAPTION_PRESET_TEMPLATES as template}
				<button
					type="button"
					class="preset-card"
					onclick={() => applyTemplate(template)}
					title={template.description}
				>
					<div class="preset-name">{template.name}</div>
					<div class="preset-cat">{template.category}</div>
				</button>
			{/each}
		</div>
	</div>

	<!-- Section 1: Typography Stack -->
	<div class="inspector-section">
		<div class="section-header">
			<Type size={13} class="sec-icon" />
			<span class="sec-title">TYPOGRAPHY & FONT</span>
		</div>

		<div class="control-row">
			<span class="control-label">Font Family</span>
			<select
				bind:value={editor.captionStyle.fontFamily}
				class="custom-select"
				aria-label="Font Family"
			>
				{#each AVAILABLE_FONTS as font}
					<option value={font.family}>{font.label} ({font.category})</option>
				{/each}
			</select>
		</div>

		<!-- Font Size -->
		<div class="control-row">
			<div class="label-with-value">
				<span class="control-label">Font Size</span>
				<span class="val-readout">{editor.captionStyle.fontSize}px</span>
			</div>
			<div class="slider-with-steppers">
				<button type="button" class="micro-btn" onclick={() => (editor.captionStyle.fontSize = Math.max(18, editor.captionStyle.fontSize - 2))}>-2</button>
				<input
					type="range"
					min="18"
					max="72"
					step="1"
					bind:value={editor.captionStyle.fontSize}
					class="custom-slider"
				/>
				<button type="button" class="micro-btn" onclick={() => (editor.captionStyle.fontSize = Math.min(72, editor.captionStyle.fontSize + 2))}>+2</button>
			</div>
		</div>

		<!-- Font Weight & Letter Spacing -->
		<div class="two-col-grid">
			<div class="control-unit">
				<span class="control-label">Weight</span>
				<select
					bind:value={editor.captionStyle.fontWeight}
					class="custom-select"
					aria-label="Font Weight"
				>
					<option value={400}>Regular (400)</option>
					<option value={600}>Semibold (600)</option>
					<option value={700}>Bold (700)</option>
					<option value={800}>ExtraBold (800)</option>
					<option value={900}>Black (900)</option>
				</select>
			</div>

			<div class="control-unit">
				<span class="control-label">Case</span>
				<div class="btn-toggle-pair">
					<button
						type="button"
						class="toggle-btn"
						class:active={editor.captionStyle.textTransform === 'uppercase'}
						onclick={() => (editor.captionStyle.textTransform = 'uppercase')}
					>
						CAPS
					</button>
					<button
						type="button"
						class="toggle-btn"
						class:active={editor.captionStyle.textTransform === 'none'}
						onclick={() => (editor.captionStyle.textTransform = 'none')}
					>
						Normal
					</button>
				</div>
			</div>
		</div>
	</div>

	<!-- Section 2: Color & Highlighting -->
	<div class="inspector-section">
		<div class="section-header">
			<Palette size={13} class="sec-icon" />
			<span class="sec-title">COLOR & HIGHLIGHT ACCENTS</span>
		</div>

		<!-- Highlight Color -->
		<div class="control-unit">
			<div class="label-with-value">
				<span class="control-label">Active Word Highlight</span>
				<div class="color-hex-tag" style="color: {editor.captionStyle.highlightColor};">
					{editor.captionStyle.highlightColor}
				</div>
			</div>
			<div class="swatches-row">
				{#each COLOR_SWATCHES_HIGHLIGHT as swatch}
					<button
						type="button"
						class="swatch-circle"
						class:active={editor.captionStyle.highlightColor === swatch.hex}
						style="background: {swatch.hex};"
						onclick={() => (editor.captionStyle.highlightColor = swatch.hex)}
						title="{swatch.label} ({swatch.hex})"
					>
						{#if editor.captionStyle.highlightColor === swatch.hex}
							<Check size={11} color="#000" />
						{/if}
					</button>
				{/each}
				<!-- Custom Color Picker Input -->
				<input
					type="color"
					bind:value={editor.captionStyle.highlightColor}
					class="custom-color-input"
					title="Pick custom highlight color"
				/>
			</div>
		</div>

		<!-- Primary Text Color -->
		<div class="control-unit">
			<div class="label-with-value">
				<span class="control-label">Base Text Color</span>
				<div class="color-hex-tag" style="color: {editor.captionStyle.color};">
					{editor.captionStyle.color}
				</div>
			</div>
			<div class="swatches-row">
				{#each COLOR_SWATCHES_TEXT as swatch}
					<button
						type="button"
						class="swatch-circle"
						class:active={editor.captionStyle.color === swatch.hex}
						style="background: {swatch.hex};"
						onclick={() => (editor.captionStyle.color = swatch.hex)}
						title="{swatch.label} ({swatch.hex})"
					>
						{#if editor.captionStyle.color === swatch.hex}
							<Check size={11} color={swatch.hex === '#FFFFFF' ? '#000' : '#FFF'} />
						{/if}
					</button>
				{/each}
				<input
					type="color"
					bind:value={editor.captionStyle.color}
					class="custom-color-input"
					title="Pick custom base text color"
				/>
			</div>
		</div>
	</div>

	<!-- Section 3: Outline & Drop Shadow -->
	<div class="inspector-section">
		<div class="section-header">
			<Layers size={13} class="sec-icon" />
			<span class="sec-title">OUTLINE & SHADOW DEPTH</span>
		</div>

		<!-- Stroke Width -->
		<div class="control-row">
			<div class="label-with-value">
				<span class="control-label">Text Outline Stroke</span>
				<span class="val-readout">{editor.captionStyle.strokeWidth}px</span>
			</div>
			<div class="slider-with-steppers">
				<input
					type="range"
					min="0"
					max="6"
					step="1"
					bind:value={editor.captionStyle.strokeWidth}
					class="custom-slider"
				/>
				<input
					type="color"
					bind:value={editor.captionStyle.strokeColor}
					class="custom-color-input"
					title="Stroke color"
				/>
			</div>
		</div>

		<!-- Drop Shadow Toggle & Blur -->
		<div class="control-unit">
			<div class="toggle-row">
				<span class="control-label">Drop Shadow</span>
				<input
					type="checkbox"
					bind:checked={editor.captionStyle.textShadow}
					class="checkbox-input"
				/>
			</div>

			{#if editor.captionStyle.textShadow}
				<div class="two-col-grid" style="margin-top: 0.4rem;">
					<div class="control-unit">
						<span class="control-label">Shadow Blur ({editor.captionStyle.shadowBlur}px)</span>
						<input
							type="range"
							min="0"
							max="24"
							step="2"
							bind:value={editor.captionStyle.shadowBlur}
							class="custom-slider"
						/>
					</div>

					<div class="control-unit">
						<span class="control-label">Shadow Distance ({editor.captionStyle.shadowDistance}px)</span>
						<input
							type="range"
							min="0"
							max="10"
							step="1"
							bind:value={editor.captionStyle.shadowDistance}
							class="custom-slider"
						/>
					</div>
				</div>
			{/if}
		</div>

		<!-- Background Box, Opacity, Line Spacing & Horizontal Position -->
		<div class="two-col-grid" style="margin-top: 0.5rem;">
			<div class="control-unit">
				<span class="control-label">Background Color</span>
				<input
					type="color"
					value={editor.captionStyle.boxBackground && editor.captionStyle.boxBackground.startsWith('#') ? editor.captionStyle.boxBackground : '#000000'}
					oninput={(e) => editor.updateCaptionStyle({ boxBackground: (e.target as HTMLInputElement).value, backgroundOpacity: editor.captionStyle.backgroundOpacity || 0.72 })}
					class="custom-slider"
					style="height: 28px; padding: 2px;"
				/>
			</div>
			<div class="control-unit">
				<span class="control-label">Box Opacity ({Math.round((editor.captionStyle.backgroundOpacity ?? 0) * 100)}%)</span>
				<input
					type="range"
					min="0"
					max="1"
					step="0.05"
					value={editor.captionStyle.backgroundOpacity ?? 0}
					oninput={(e) => editor.updateCaptionStyle({ backgroundOpacity: parseFloat((e.target as HTMLInputElement).value) })}
					class="custom-slider"
				/>
			</div>
		</div>

		<div class="two-col-grid" style="margin-top: 0.5rem;">
			<div class="control-unit">
				<span class="control-label">Line Spacing ({(editor.captionStyle.lineHeight ?? 1.15).toFixed(2)})</span>
				<input
					type="range"
					min="0.9"
					max="1.8"
					step="0.05"
					value={editor.captionStyle.lineHeight ?? 1.15}
					oninput={(e) => editor.updateCaptionStyle({ lineHeight: parseFloat((e.target as HTMLInputElement).value) })}
					class="custom-slider"
				/>
			</div>
			<div class="control-unit">
				<span class="control-label">Horizontal Pos ({editor.captionStyle.positionX ?? 50}%)</span>
				<input
					type="range"
					min="15"
					max="85"
					step="1"
					value={editor.captionStyle.positionX ?? 50}
					oninput={(e) => editor.updateCaptionStyle({ positionX: parseInt((e.target as HTMLInputElement).value, 10) })}
					class="custom-slider"
				/>
			</div>
		</div>
	</div>

	<!-- Section 4: Maximum Words Per Group (Dynamic Chunking) -->
	<div class="inspector-section">
		<div class="section-header">
			<Sliders size={13} class="sec-icon" />
			<span class="sec-title">MAX WORDS PER GROUP (CHUNKING)</span>
		</div>

		<div class="chunking-options-grid">
			{#each chunkingOptions as opt}
				<button
					type="button"
					class="chunk-btn"
					class:active={editor.captionStyle.maxWordsPerGroup === opt.value}
					onclick={() => (editor.captionStyle.maxWordsPerGroup = opt.value)}
				>
					<span class="chunk-val">{opt.label}</span>
					<span class="chunk-desc">{opt.desc}</span>
				</button>
			{/each}
		</div>
	</div>

	<!-- Section 5: Caption Animation Presets -->
	<div class="inspector-section">
		<div class="section-header">
			<Flame size={13} class="sec-icon" />
			<span class="sec-title">ANIMATION PRESET (5 POLISHED MODES)</span>
		</div>

		<div class="animation-presets-stack">
			{#each animationPresetsList as preset}
				<button
					type="button"
					class="anim-preset-btn"
					class:active={editor.captionStyle.animationPreset === preset.id}
					onclick={() => (editor.captionStyle.animationPreset = preset.id)}
				>
					<div class="anim-left">
						<div class="anim-label">{preset.label}</div>
						<div class="anim-desc">{preset.desc}</div>
					</div>
					{#if editor.captionStyle.animationPreset === preset.id}
						<Check size={14} class="check-icon" />
					{/if}
				</button>
			{/each}
		</div>
	</div>

	<!-- Section 6: Placement & Platform Safe Area Guides -->
	<div class="inspector-section">
		<div class="section-header">
			<Shield size={13} class="sec-icon" />
			<span class="sec-title">PLACEMENT & SAFE ZONES</span>
		</div>

		<!-- Vertical Placement Slider -->
		<div class="control-row">
			<div class="label-with-value">
				<span class="control-label">Vertical Position</span>
				<span class="val-readout">{editor.captionStyle.positionY}% from top</span>
			</div>
			<input
				type="range"
				min="15"
				max="88"
				step="1"
				bind:value={editor.captionStyle.positionY}
				class="custom-slider"
			/>
		</div>

		<!-- Placement Preset Shortcuts -->
		<div class="placement-presets-row">
			<button type="button" class="place-pill" onclick={() => setPlacement(22)}>Top (22%)</button>
			<button type="button" class="place-pill" onclick={() => setPlacement(50)}>Center (50%)</button>
			<button type="button" class="place-pill" onclick={() => setPlacement(76)}>Lower 3rd (76%)</button>
			<button type="button" class="place-pill" onclick={() => setPlacement(84)}>Bottom (84%)</button>
		</div>

		<!-- Horizontal Alignment -->
		<div class="control-row" style="margin-top: 0.5rem;">
			<span class="control-label">Horizontal Alignment</span>
			<div class="align-btn-group">
				<button
					type="button"
					class="align-btn"
					class:active={editor.captionStyle.textAlign === 'left'}
					onclick={() => setAlign('left')}
					title="Align Left"
				>
					<AlignLeft size={13} />
				</button>
				<button
					type="button"
					class="align-btn"
					class:active={editor.captionStyle.textAlign === 'center'}
					onclick={() => setAlign('center')}
					title="Align Center"
				>
					<AlignCenter size={13} />
				</button>
				<button
					type="button"
					class="align-btn"
					class:active={editor.captionStyle.textAlign === 'right'}
					onclick={() => setAlign('right')}
					title="Align Right"
				>
					<AlignRight size={13} />
				</button>
			</div>
		</div>

		<!-- Safe Zone Overlay Toggle -->
		<div class="safe-toggle-card">
			<div class="safe-toggle-left">
				<span class="safe-toggle-title">Platform Safe-Area Guides</span>
				<span class="safe-toggle-desc">Overlay TikTok, Reels, and Shorts exclusion gutters</span>
			</div>
			<input
				type="checkbox"
				bind:checked={editor.captionStyle.safeAreaGuides}
				class="checkbox-input"
			/>
		</div>
	</div>

	<!-- Section 7: Whisper Phoneme Timing Verification -->
	<div class="inspector-section sync-telemetry-section">
		<div class="sync-header">
			<ShieldCheck size={14} class="sync-icon" />
			<span class="sync-title">WHISPER v3 PHONEME SYNCHRONIZATION</span>
		</div>
		<p class="sync-desc">
			Every word contains sub-frame start and end timestamps extracted from the demuxed audio stream.
		</p>
		<div class="sync-stats-row">
			<span class="stat-badge">{editor.captionSegments.length} Caption Segments</span>
			<span class="stat-badge">Lip-Sync Locked</span>
		</div>
	</div>
</div>

<style>
	.caption-inspector-container {
		display: flex;
		flex-direction: column;
		gap: 0.85rem;
		user-select: none;
	}

	.inspector-section {
		background: #09090f;
		border: 1px solid var(--border-medium);
		border-radius: 4px;
		padding: 0.75rem 0.85rem;
		display: flex;
		flex-direction: column;
		gap: 0.65rem;
	}

	.section-header {
		display: flex;
		align-items: center;
		gap: 0.45rem;
		border-bottom: 1px solid var(--border-subtle);
		padding-bottom: 0.4rem;
	}

	:global(.sec-icon) {
		color: var(--color-lime);
	}

	.sec-title {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		font-weight: 800;
		color: var(--color-lime);
		letter-spacing: 0.08em;
	}

	/* Presets Carousel Grid */
	.presets-scroll-grid {
		display: grid;
		grid-template-columns: repeat(2, 1fr);
		gap: 0.4rem;
	}

	.preset-card {
		background: #11111a;
		border: 1px solid var(--border-subtle);
		border-radius: 4px;
		padding: 6px 8px;
		text-align: left;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.preset-card:hover {
		background: #171724;
		border-color: var(--color-lime);
	}

	.preset-name {
		font-family: var(--font-display);
		font-size: 0.75rem;
		font-weight: 700;
		color: #fff;
	}

	.preset-cat {
		font-family: var(--font-mono);
		font-size: 0.5rem;
		color: var(--text-muted);
	}

	/* Controls */
	.control-row {
		display: flex;
		flex-direction: column;
		gap: 0.25rem;
	}

	.control-unit {
		display: flex;
		flex-direction: column;
		gap: 0.25rem;
	}

	.control-label {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		color: var(--text-secondary);
		font-weight: 600;
	}

	.label-with-value {
		display: flex;
		justify-content: space-between;
		align-items: center;
	}

	.val-readout {
		font-family: var(--font-mono);
		font-size: 0.625rem;
		font-weight: 700;
		color: var(--color-lime);
	}

	.custom-select {
		background: #111118;
		border: 1px solid var(--border-subtle);
		color: #fff;
		font-family: var(--font-mono);
		font-size: 0.6875rem;
		padding: 5px 8px;
		border-radius: 3px;
		outline: none;
		cursor: pointer;
	}

	.custom-select:focus {
		border-color: var(--color-lime);
	}

	.slider-with-steppers {
		display: flex;
		align-items: center;
		gap: 0.35rem;
	}

	.micro-btn {
		background: #151520;
		border: 1px solid var(--border-subtle);
		color: var(--text-secondary);
		font-family: var(--font-mono);
		font-size: 0.5rem;
		padding: 2px 5px;
		border-radius: 2px;
		cursor: pointer;
	}

	.micro-btn:hover {
		color: #fff;
		border-color: var(--border-medium);
	}

	.custom-slider {
		flex: 1;
		accent-color: var(--color-lime);
		cursor: pointer;
	}

	.two-col-grid {
		display: grid;
		grid-template-columns: 1fr 1fr;
		gap: 0.5rem;
	}

	.btn-toggle-pair {
		display: flex;
		border: 1px solid var(--border-subtle);
		border-radius: 3px;
		overflow: hidden;
	}

	.toggle-btn {
		flex: 1;
		background: #11111a;
		border: none;
		color: var(--text-secondary);
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		font-weight: 700;
		padding: 5px;
		cursor: pointer;
	}

	.toggle-btn.active {
		background: var(--color-lime);
		color: #000;
	}

	/* Swatches */
	.color-hex-tag {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		font-weight: 700;
	}

	.swatches-row {
		display: flex;
		align-items: center;
		gap: 0.35rem;
		flex-wrap: wrap;
	}

	.swatch-circle {
		width: 22px;
		height: 22px;
		border-radius: 50%;
		border: 1px solid rgba(255, 255, 255, 0.2);
		cursor: pointer;
		display: flex;
		align-items: center;
		justify-content: center;
		transition: transform 0.1s ease;
	}

	.swatch-circle:hover {
		transform: scale(1.15);
	}

	.swatch-circle.active {
		border-color: #fff;
		box-shadow: 0 0 6px rgba(255, 255, 255, 0.6);
	}

	.custom-color-input {
		width: 22px;
		height: 22px;
		border-radius: 50%;
		border: 1px solid var(--border-medium);
		background: transparent;
		cursor: pointer;
		padding: 0;
	}

	.toggle-row {
		display: flex;
		align-items: center;
		justify-content: space-between;
	}

	.checkbox-input {
		accent-color: var(--color-lime);
		cursor: pointer;
		width: 15px;
		height: 15px;
	}

	/* Chunking Grid */
	.chunking-options-grid {
		display: grid;
		grid-template-columns: repeat(3, 1fr);
		gap: 0.35rem;
	}

	.chunk-btn {
		background: #11111a;
		border: 1px solid var(--border-subtle);
		border-radius: 3px;
		padding: 5px 4px;
		display: flex;
		flex-direction: column;
		align-items: center;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.chunk-btn:hover {
		border-color: var(--border-medium);
	}

	.chunk-btn.active {
		border-color: var(--color-lime);
		background: rgba(212, 255, 0, 0.1);
	}

	.chunk-val {
		font-family: var(--font-mono);
		font-size: 0.625rem;
		font-weight: 700;
		color: #fff;
	}

	.chunk-btn.active .chunk-val {
		color: var(--color-lime);
	}

	.chunk-desc {
		font-family: var(--font-mono);
		font-size: 0.45rem;
		color: var(--text-muted);
	}

	/* Animation Presets Stack */
	.animation-presets-stack {
		display: flex;
		flex-direction: column;
		gap: 0.35rem;
	}

	.anim-preset-btn {
		background: #11111a;
		border: 1px solid var(--border-subtle);
		border-radius: 4px;
		padding: 6px 8px;
		display: flex;
		align-items: center;
		justify-content: space-between;
		cursor: pointer;
		transition: all 0.15s ease;
		text-align: left;
	}

	.anim-preset-btn:hover {
		background: #161622;
		border-color: var(--border-medium);
	}

	.anim-preset-btn.active {
		border-color: var(--color-lime);
		background: rgba(212, 255, 0, 0.08);
	}

	.anim-label {
		font-family: var(--font-display);
		font-size: 0.8125rem;
		font-weight: 700;
		color: #fff;
	}

	.anim-preset-btn.active .anim-label {
		color: var(--color-lime);
	}

	.anim-desc {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		color: var(--text-muted);
	}

	:global(.check-icon) {
		color: var(--color-lime);
	}

	/* Placement */
	.placement-presets-row {
		display: grid;
		grid-template-columns: repeat(4, 1fr);
		gap: 0.3rem;
	}

	.place-pill {
		background: #111118;
		border: 1px solid var(--border-subtle);
		color: var(--text-secondary);
		font-family: var(--font-mono);
		font-size: 0.5rem;
		padding: 4px;
		border-radius: 2px;
		cursor: pointer;
	}

	.place-pill:hover {
		color: var(--color-lime);
		border-color: var(--color-lime);
	}

	.align-btn-group {
		display: flex;
		border: 1px solid var(--border-subtle);
		border-radius: 3px;
		overflow: hidden;
	}

	.align-btn {
		flex: 1;
		background: #11111a;
		border: none;
		color: var(--text-secondary);
		padding: 5px;
		cursor: pointer;
		display: flex;
		align-items: center;
		justify-content: center;
	}

	.align-btn.active {
		background: var(--color-lime);
		color: #000;
	}

	.safe-toggle-card {
		background: #0e0e16;
		border: 1px solid var(--border-subtle);
		border-radius: 3px;
		padding: 6px 8px;
		display: flex;
		align-items: center;
		justify-content: space-between;
		margin-top: 0.35rem;
	}

	.safe-toggle-left {
		display: flex;
		flex-direction: column;
	}

	.safe-toggle-title {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		font-weight: 700;
		color: #fff;
	}

	.safe-toggle-desc {
		font-family: var(--font-mono);
		font-size: 0.45rem;
		color: var(--text-muted);
	}

	/* Sync Telemetry */
	.sync-telemetry-section {
		border-color: rgba(212, 255, 0, 0.25);
		background: rgba(212, 255, 0, 0.03);
	}

	.sync-header {
		display: flex;
		align-items: center;
		gap: 0.35rem;
	}

	:global(.sync-icon) {
		color: var(--color-lime);
	}

	.sync-title {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		font-weight: 800;
		color: var(--color-lime);
		letter-spacing: 0.06em;
	}

	.sync-desc {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		color: var(--text-secondary);
		margin: 0;
		line-height: 1.35;
	}

	.sync-stats-row {
		display: flex;
		gap: 0.4rem;
	}

	.stat-badge {
		background: #111118;
		border: 1px solid var(--border-subtle);
		color: var(--text-muted);
		font-family: var(--font-mono);
		font-size: 0.5rem;
		padding: 2px 6px;
		border-radius: 2px;
	}
</style>
