/**
 * FRAMORA Authentication & User Identity Types
 */

export interface User {
	id: string;
	email: string;
	full_name: string | null;
	role?: 'owner' | 'admin' | 'user' | string;
	is_active: boolean;
	is_suspended?: boolean;
	suspended_at?: string | null;
	suspension_reason?: string | null;
	is_superuser: boolean;
	storage_quota_bytes: number;
	used_storage_bytes: number;
	storage_usage_percent: number;
	preferences_json?: Record<string, any> | null;
	password_changed_at?: string | null;
	created_at: string;
	updated_at: string;
}

export interface UserPreferences {
	default_aspect_ratio: '16:9' | '9:16' | '1:1' | '4:5' | '21:9' | string;
	default_fps: 24 | 30 | 60 | number;
	preferred_preview_quality: '1080p' | '720p' | '540p' | '360p' | string;
	default_export_preset: 'h264_high' | 'h264_fast' | 'prores' | string;
	snap_to_grid: boolean;
	auto_save_interval_sec: number;
	bio?: string;
	studio_handle?: string;
}

export interface AccountSecurityInfo {
	password_last_changed: string | null;
	active_sessions_count: number;
	created_at: string;
	two_factor_recommended: boolean;
	security_standard: string;
}

export interface AuthoritativeStorage {
	total_quota_bytes: number;
	used_asset_bytes: number;
	used_render_bytes: number;
	total_used_bytes: number;
	available_bytes: number;
	percent_used: number;
	asset_count: number;
	render_count: number;
}

export interface UpdateProfilePayload {
	full_name?: string;
	bio?: string;
	studio_handle?: string;
}

export interface ChangePasswordPayload {
	current_password: string;
	new_password: string;
}

export interface DeleteAccountPayload {
	current_password: string;
	confirmation_text: string;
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
