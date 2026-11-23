// @ts-nocheck
// Phase 2I.4: Unified Media Library & Professional Export Center Tests
import assert from 'node:assert';

console.log('=== FRAMORA Phase 2I.4 Media Library & Export Center Test Suite ===\n');

// -------------------------------------------------------------
// Test 1: Media Library Type Filtering & Search Logic
// -------------------------------------------------------------
console.log('[Test 1] Testing Media Asset Search & Filter Logic...');

const mockAssets = [
	{
		id: 'asset-01',
		original_filename: 'b-roll-tokyo-night.mp4',
		media_type: 'video',
		file_size_bytes: 52428800, // 50MB
		duration_seconds: 45.2,
		created_at: '2026-03-20T10:00:00Z',
		referencing_projects: [{ id: 'p1', title: 'Cyberpunk Teaser' }]
	},
	{
		id: 'asset-02',
		original_filename: 'synthwave-soundtrack.mp3',
		media_type: 'audio',
		file_size_bytes: 8388608, // 8MB
		duration_seconds: 180.0,
		created_at: '2026-03-21T12:00:00Z',
		referencing_projects: []
	},
	{
		id: 'asset-03',
		original_filename: 'neon-poster.png',
		media_type: 'image',
		file_size_bytes: 2097152, // 2MB
		duration_seconds: null,
		created_at: '2026-03-22T08:30:00Z',
		referencing_projects: []
	},
	{
		id: 'asset-04',
		original_filename: 'interview-director.mp4',
		media_type: 'video',
		file_size_bytes: 104857600, // 100MB
		duration_seconds: 120.5,
		created_at: '2026-03-23T14:15:00Z',
		referencing_projects: [{ id: 'p2', title: 'Docu Series' }]
	}
];

function filterAssets(assets, mediaTypeFilter, searchQuery) {
	return assets.filter(item => {
		const matchesType = mediaTypeFilter === 'all' || item.media_type === mediaTypeFilter;
		const matchesSearch = !searchQuery || item.original_filename.toLowerCase().includes(searchQuery.toLowerCase());
		return matchesType && matchesSearch;
	});
}

// Check type filters
assert.strictEqual(filterAssets(mockAssets, 'all', '').length, 4, 'All filter returns 4 assets');
assert.strictEqual(filterAssets(mockAssets, 'video', '').length, 2, 'Video filter returns 2 assets');
assert.strictEqual(filterAssets(mockAssets, 'audio', '').length, 1, 'Audio filter returns 1 asset');
assert.strictEqual(filterAssets(mockAssets, 'image', '').length, 1, 'Image filter returns 1 asset');

// Check search query
assert.strictEqual(filterAssets(mockAssets, 'all', 'tokyo').length, 1, 'Search query "tokyo" returns 1 asset');
assert.strictEqual(filterAssets(mockAssets, 'video', 'poster').length, 0, 'Cross-type search returns 0');
assert.strictEqual(filterAssets(mockAssets, 'all', '.mp4').length, 2, 'Extension search returns 2 assets');
console.log('  -> PASSED: Media filtering and search verified.');

// -------------------------------------------------------------
// Test 2: Sorting Logic (Date, Name, Size, Duration)
// -------------------------------------------------------------
console.log('\n[Test 2] Testing Media Asset Sorting Invariants...');

function sortAssets(assets, sortBy, sortOrder = 'asc') {
	const cloned = [...assets];
	const multiplier = sortOrder === 'desc' ? -1 : 1;

	cloned.sort((a, b) => {
		if (sortBy === 'date') {
			return multiplier * (new Date(a.created_at).getTime() - new Date(b.created_at).getTime());
		}
		if (sortBy === 'name') {
			return multiplier * a.original_filename.localeCompare(b.original_filename);
		}
		if (sortBy === 'size') {
			return multiplier * (a.file_size_bytes - b.file_size_bytes);
		}
		if (sortBy === 'duration') {
			const durA = a.duration_seconds || 0;
			const durB = b.duration_seconds || 0;
			return multiplier * (durA - durB);
		}
		return 0;
	});

	return cloned;
}

const sortedByDateDesc = sortAssets(mockAssets, 'date', 'desc');
assert.strictEqual(sortedByDateDesc[0].id, 'asset-04', 'Newest asset should be asset-04');
assert.strictEqual(sortedByDateDesc[3].id, 'asset-01', 'Oldest asset should be asset-01');

const sortedBySizeDesc = sortAssets(mockAssets, 'size', 'desc');
assert.strictEqual(sortedBySizeDesc[0].id, 'asset-04', 'Largest asset (100MB) is first');
assert.strictEqual(sortedBySizeDesc[3].id, 'asset-03', 'Smallest asset (2MB) is last');

const sortedByNameAsc = sortAssets(mockAssets, 'name', 'asc');
assert.strictEqual(sortedByNameAsc[0].original_filename, 'b-roll-tokyo-night.mp4');
console.log('  -> PASSED: Sorting by date, size, name verified.');

// -------------------------------------------------------------
// Test 3: Safe Deletion Dependency Protection (409 Guard)
// -------------------------------------------------------------
console.log('\n[Test 3] Testing Safe Deletion & Dependency Conflict Guard...');

function canDeleteAssetDirectly(asset, force = false) {
	if (force) return { allowed: true, reason: 'Forced deletion by user override' };
	if (asset.referencing_projects && asset.referencing_projects.length > 0) {
		return {
			allowed: false,
			status: 409,
			code: 'ASSET_IN_USE',
			message: `Asset is referenced by ${asset.referencing_projects.length} project(s).`,
			referencing_projects: asset.referencing_projects
		};
	}
	return { allowed: true, reason: 'Asset has zero active references' };
}

const checkInUse = canDeleteAssetDirectly(mockAssets[0], false);
assert.strictEqual(checkInUse.allowed, false, 'Referenced asset cannot be directly deleted');
assert.strictEqual(checkInUse.status, 409, 'Conflict status 409 returned');
assert.strictEqual(checkInUse.referencing_projects.length, 1);

const checkUnused = canDeleteAssetDirectly(mockAssets[1], false);
assert.strictEqual(checkUnused.allowed, true, 'Unreferenced asset can be deleted without warning');

const checkForceOverride = canDeleteAssetDirectly(mockAssets[0], true);
assert.strictEqual(checkForceOverride.allowed, true, 'Force flag bypasses dependency guard');
console.log('  -> PASSED: Safe deletion 409 conflict and force override verified.');

// -------------------------------------------------------------
// Test 4: Storage Quota & Capacity Calculation
// -------------------------------------------------------------
console.log('\n[Test 4] Testing Storage Quota & Ingestion Capacity Verification...');

const userQuota = {
	total_quota_bytes: 10 * 1024 * 1024 * 1024, // 10 GB
	used_asset_bytes: 2 * 1024 * 1024 * 1024,   // 2 GB
	used_render_bytes: 1 * 1024 * 1024 * 1024   // 1 GB
};

function calculateStorageMetrics(quota) {
	const totalUsed = quota.used_asset_bytes + quota.used_render_bytes;
	const available = Math.max(0, quota.total_quota_bytes - totalUsed);
	const percent = (totalUsed / quota.total_quota_bytes) * 100;
	return { totalUsed, available, percent };
}

const metrics = calculateStorageMetrics(userQuota);
assert.strictEqual(metrics.totalUsed, 3 * 1024 * 1024 * 1024, 'Total used is 3GB');
assert.strictEqual(metrics.available, 7 * 1024 * 1024 * 1024, 'Available storage is 7GB');
assert.strictEqual(metrics.percent, 30, 'Used storage is 30%');

function validateUpload(fileSizeBytes, availableStorageBytes) {
	if (fileSizeBytes > availableStorageBytes) {
		return { valid: false, error: 'Storage quota exceeded. Please free space or upgrade.' };
	}
	return { valid: true };
}

assert.strictEqual(validateUpload(500 * 1024 * 1024, metrics.available).valid, true, '500MB upload fits in 7GB');
assert.strictEqual(validateUpload(8 * 1024 * 1024 * 1024, metrics.available).valid, false, '8GB upload exceeds 7GB');
console.log('  -> PASSED: Storage telemetry and upload capacity validation verified.');

// -------------------------------------------------------------
// Test 5: Export Lifecycle & Retry/Cancel Rules
// -------------------------------------------------------------
console.log('\n[Test 5] Testing Export Status Lifecycle, Polling, & Retry Matrix...');

const mockExports = [
	{ id: 'job-1', status: 'completed', progress: 100, project_id: 'p1' },
	{ id: 'job-2', status: 'processing', progress: 45, project_id: 'p1' },
	{ id: 'job-3', status: 'queued', progress: 0, project_id: 'p2' },
	{ id: 'job-4', status: 'failed', progress: 30, error_message: 'FFmpeg transcode error' },
	{ id: 'job-5', status: 'cancelled', progress: 15, error_message: 'User cancelled' }
];

function shouldPollExports(exportsList) {
	return exportsList.some(job => job.status === 'queued' || job.status === 'processing');
}

assert.strictEqual(shouldPollExports(mockExports), true, 'Active queued/processing renders require polling');
assert.strictEqual(
	shouldPollExports([mockExports[0], mockExports[3], mockExports[4]]),
	false,
	'Terminal states (completed, failed, cancelled) stop polling'
);

function canCancelExport(job) {
	return job.status === 'queued' || job.status === 'processing';
}

function canRetryExport(job) {
	return job.status === 'failed' || job.status === 'cancelled';
}

assert.strictEqual(canCancelExport(mockExports[1]), true, 'Can cancel processing job');
assert.strictEqual(canCancelExport(mockExports[0]), false, 'Cannot cancel completed job');
assert.strictEqual(canRetryExport(mockExports[3]), true, 'Can retry failed job');
assert.strictEqual(canRetryExport(mockExports[4]), true, 'Can retry cancelled job');
assert.strictEqual(canRetryExport(mockExports[1]), false, 'Cannot retry active job');

console.log('  -> PASSED: Export lifecycle, polling triggers, and retry/cancel matrix verified.');

console.log('\n======================================================');
console.log('  ALL PHASE 2I.4 UNIT & INVARIANT TESTS PASSED (5/5)');
console.log('======================================================\n');
