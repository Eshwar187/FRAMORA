/**
 * FRAMORA Authentication & User Identity Types
 */

export interface User {
	id: string;
	email: string;
	full_name: string | null;
	is_active: boolean;
	is_superuser: boolean;
	storage_quota_bytes: number;
	used_storage_bytes: number;
	storage_usage_percent: number;
	created_at: string;
	updated_at: string;
}

export interface AuthTokens {
	access_token: string;
	refresh_token?: string; // Optional on client if held in HttpOnly cookie
	token_type: string;
	expires_in_seconds: number;
}

export interface LoginResponse extends AuthTokens {
	user?: User;
}

export interface RegisterRequest {
	email: string;
	password: string;
	full_name?: string;
}

export interface LoginRequest {
	email: string;
	password: string;
	remember_me?: boolean;
}

export interface ForgotPasswordRequest {
	email: string;
}

export interface ForgotPasswordResponse {
	message: string;
	status: string;
	dev_reset_token?: string;
}

export interface ValidateResetTokenResponse {
	valid: boolean;
	email?: string | null;
	message: string;
}

export interface ResetPasswordRequest {
	token: string;
	new_password: string;
}

export interface PasswordStrength {
	score: number; // 0 (weak) to 4 (very strong)
	label: 'Very Weak' | 'Weak' | 'Fair' | 'Strong' | 'Optimal';
	color: string;
	hasMinLength: boolean;
	hasUppercase: boolean;
	hasLowercase: boolean;
	hasNumber: boolean;
	hasSpecial: boolean;
}
