// @ts-nocheck
// Phase 2I.5: Account Settings, Security & User Experience Tests
import assert from 'node:assert';

console.log('=== FRAMORA Phase 2I.5 Account Settings & Security Test Suite ===\n');

// -------------------------------------------------------------
// Test 1: Studio Profile Validation & Slug Normalization
// -------------------------------------------------------------
console.log('[Test 1] Testing Studio Profile Normalization & Invariants...');

function normalizeStudioHandle(raw) {
	if (!raw) return '';
	return raw.trim().replace(/^@/, '').toLowerCase().replace(/[^a-z0-9_-]/g, '');
}

assert.strictEqual(normalizeStudioHandle('@Apex_Cinema'), 'apex_cinema');
assert.strictEqual(normalizeStudioHandle('  @Post-House-2026!  '), 'post-house-2026');
assert.strictEqual(normalizeStudioHandle(''), '');

function validateProfileUpdate(fullName) {
	if (typeof fullName !== 'string') return { valid: false, error: 'Name must be string' };
	const trimmed = fullName.trim();
	if (trimmed.length === 0) return { valid: false, error: 'Studio name cannot be empty' };
	if (trimmed.length > 255) return { valid: false, error: 'Studio name exceeds 255 characters' };
	return { valid: true, name: trimmed };
}

assert.strictEqual(validateProfileUpdate('   Apex Studios   ').valid, true);
assert.strictEqual(validateProfileUpdate('   Apex Studios   ').name, 'Apex Studios');
assert.strictEqual(validateProfileUpdate('   ').valid, false);
console.log('  -> PASSED: Studio profile normalization & validation verified.');

// -------------------------------------------------------------
// Test 2: Password Complexity & Strength Assessment
// -------------------------------------------------------------
console.log('\n[Test 2] Testing Password Strength & Invariant Rules...');

function computePasswordStrength(password) {
	if (!password) return { score: 0, label: 'None' };
	let score = 0;
	if (password.length >= 8) score++;
	if (/[A-Z]/.test(password) && /[a-z]/.test(password)) score++;
	if (/\d/.test(password)) score++;
	if (/[^A-Za-z0-9]/.test(password)) score++;

	const labels = ['Weak', 'Weak', 'Fair', 'Strong', 'Optimal'];
	return { score, label: labels[score] };
}

assert.strictEqual(computePasswordStrength('simple').score, 0);
assert.strictEqual(computePasswordStrength('simplepw').score, 1);
assert.strictEqual(computePasswordStrength('SimplePass').score, 2);
assert.strictEqual(computePasswordStrength('SimplePass12').score, 3);
assert.strictEqual(computePasswordStrength('MasterPass2026!').score, 4);
assert.strictEqual(computePasswordStrength('MasterPass2026!').label, 'Optimal');

function validatePasswordChange(currentPass, newPass, confirmPass) {
	if (!currentPass) return { valid: false, error: 'Current password required' };
	if (!newPass || newPass.length < 8) return { valid: false, error: 'New password must be at least 8 characters' };
	if (newPass !== confirmPass) return { valid: false, error: 'New passwords do not match' };
	if (currentPass === newPass) return { valid: false, error: 'New password must be distinct from current password' };
	return { valid: true };
}

assert.strictEqual(validatePasswordChange('OldPass123!', 'OldPass123!', 'OldPass123!').valid, false, 'Identical password rejected');
assert.strictEqual(validatePasswordChange('OldPass123!', 'NewPass123!', 'Mismatch123!').valid, false, 'Mismatched confirmation rejected');
assert.strictEqual(validatePasswordChange('OldPass123!', 'short', 'short').valid, false, 'Short password rejected');
assert.strictEqual(validatePasswordChange('OldPass123!', 'BrandNewPass2026!', 'BrandNewPass2026!').valid, true, 'Valid password accepted');
console.log('  -> PASSED: Password strength & validation invariants verified.');

// -------------------------------------------------------------
// Test 3: Preferences Fallback & Editor Translation
// -------------------------------------------------------------
console.log('\n[Test 3] Testing User Preferences Merging & Editor Translation...');

const STUDIO_DEFAULTS = {
	default_aspect_ratio: '16:9',
	default_fps: 30,
	preferred_preview_quality: '720p',
	default_export_preset: 'h264_high',
	snap_to_grid: true,
	auto_save_interval_sec: 30
};

function mergePreferences(userOverrides) {
	return {
		...STUDIO_DEFAULTS,
		...(userOverrides || {})
	};
}

const merged = mergePreferences({ default_aspect_ratio: '9:16', snap_to_grid: false });
assert.strictEqual(merged.default_aspect_ratio, '9:16');
assert.strictEqual(merged.default_fps, 30, 'Default fps preserved');
assert.strictEqual(merged.snap_to_grid, false);
assert.strictEqual(merged.preferred_preview_quality, '720p');

function translatePreviewQualityToScale(qualitySetting) {
	if (qualitySetting === '1080p') return 'full';
	if (qualitySetting === '720p') return 'half';
	if (qualitySetting === '540p' || qualitySetting === '360p') return 'quarter';
	return 'full';
}

assert.strictEqual(translatePreviewQualityToScale('1080p'), 'full');
assert.strictEqual(translatePreviewQualityToScale('720p'), 'half');
assert.strictEqual(translatePreviewQualityToScale('360p'), 'quarter');
console.log('  -> PASSED: Preferences merging & editor scale mapping verified.');

// -------------------------------------------------------------
// Test 4: Authoritative Storage Metric Calculations
// -------------------------------------------------------------
console.log('\n[Test 4] Testing Storage Calculations & Multi-Segment Allocation...');

function calculateStorageBreakdown(totalQuota, usedAssetBytes, usedRenderBytes) {
	const totalUsed = usedAssetBytes + usedRenderBytes;
	const available = Math.max(0, totalQuota - totalUsed);
	const percentUsed = totalQuota > 0 ? (totalUsed / totalQuota) * 100 : 0;
	const assetPercent = totalQuota > 0 ? (usedAssetBytes / totalQuota) * 100 : 0;
	const renderPercent = totalQuota > 0 ? (usedRenderBytes / totalQuota) * 100 : 0;

	return {
		totalUsed,
		available,
		percentUsed: Math.min(100, Math.round(percentUsed * 10) / 10),
		assetPercent: Math.min(100, Math.round(assetPercent * 10) / 10),
		renderPercent: Math.min(100, Math.round(renderPercent * 10) / 10)
	};
}

const fiveGB = 5 * 1024 * 1024 * 1024;
const oneGB = 1 * 1024 * 1024 * 1024;
const halfGB = 512 * 1024 * 1024;

const storage = calculateStorageBreakdown(fiveGB, oneGB, halfGB);
assert.strictEqual(storage.totalUsed, 1.5 * 1024 * 1024 * 1024);
assert.strictEqual(storage.available, 3.5 * 1024 * 1024 * 1024);
assert.strictEqual(storage.percentUsed, 30.0);
assert.strictEqual(storage.assetPercent, 20.0);
assert.strictEqual(storage.renderPercent, 10.0);
console.log('  -> PASSED: Authoritative storage breakdown calculations verified.');

// -------------------------------------------------------------
// Test 5: Account Deactivation Invariant & Phrase Guard
// -------------------------------------------------------------
console.log('\n[Test 5] Testing Account Deactivation Phrase & Re-Auth Guard...');

function validateDeactivationRequest(currentPassword, confirmationPhrase) {
	if (!currentPassword) {
		return { allowed: false, error: 'Current password is required to verify identity' };
	}
	if (!confirmationPhrase || confirmationPhrase.trim() !== 'DELETE MY STUDIO ACCOUNT') {
		return { allowed: false, error: 'Confirmation phrase must exactly match "DELETE MY STUDIO ACCOUNT"' };
	}
	return { allowed: true };
}

assert.strictEqual(validateDeactivationRequest('', 'DELETE MY STUDIO ACCOUNT').allowed, false);
assert.strictEqual(validateDeactivationRequest('mypassword', 'delete my studio account').allowed, false, 'Lowercase phrase rejected');
assert.strictEqual(validateDeactivationRequest('mypassword', 'delete').allowed, false);
assert.strictEqual(validateDeactivationRequest('mypassword', 'DELETE MY STUDIO ACCOUNT').allowed, true);
console.log('  -> PASSED: Deactivation safety checks & phrase confirmation verified.');

console.log('\n======================================================');
console.log('  ALL PHASE 2I.5 UNIT & INVARIANT TESTS PASSED (5/5)');
console.log('======================================================\n');
