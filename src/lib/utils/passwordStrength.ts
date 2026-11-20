import type { PasswordStrength } from '$lib/types/auth';

/**
 * Calculates cryptographic and structural password strength.
 */
export function evaluatePasswordStrength(password: string): PasswordStrength {
	const hasMinLength = password.length >= 8;
	const hasOptimalLength = password.length >= 12;
	const hasUppercase = /[A-Z]/.test(password);
	const hasLowercase = /[a-z]/.test(password);
	const hasNumber = /[0-9]/.test(password);
	const hasSpecial = /[^A-Za-z0-9]/.test(password);

	if (!password || password.length === 0) {
		return {
			score: 0,
			label: 'Very Weak',
			color: '#ef4444',
			hasMinLength: false,
			hasUppercase: false,
			hasLowercase: false,
			hasNumber: false,
			hasSpecial: false
		};
	}

	let points = 0;
	if (hasMinLength) points += 1;
	if (hasOptimalLength) points += 1;
	if (hasUppercase && hasLowercase) points += 1;
	if (hasNumber) points += 1;
	if (hasSpecial) points += 1;

	let score = 0;
	let label: PasswordStrength['label'] = 'Very Weak';
	let color = '#ef4444';

	if (points >= 5) {
		score = 4;
		label = 'Optimal';
		color = '#D4FF00'; // Brand Acid Lime
	} else if (points === 4) {
		score = 3;
		label = 'Strong';
		color = '#a3e635';
	} else if (points === 3) {
		score = 2;
		label = 'Fair';
		color = '#facc15';
	} else if (points >= 1) {
		score = 1;
		label = 'Weak';
		color = '#fb923c';
	} else {
		score = 0;
		label = 'Very Weak';
		color = '#ef4444';
	}

	return {
		score,
		label,
		color,
		hasMinLength,
		hasUppercase,
		hasLowercase,
		hasNumber,
		hasSpecial
	};
}
