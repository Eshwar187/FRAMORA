import type {
	User,
	RegisterRequest,
	LoginRequest,
	LoginResponse,
	ForgotPasswordResponse,
	ValidateResetTokenResponse,
	ResetPasswordRequest
} from '$lib/types/auth';

/**
 * Authentication Client
 * Interacts with SvelteKit /api/auth endpoints which handle HttpOnly cookie rotation,
 * CSRF mitigation, and proxying to the FastAPI backend.
 */
export class AuthClient {
	/**
	 * Register a new user account.
	 */
	static async register(payload: RegisterRequest): Promise<User> {
		const res = await fetch('/api/auth/register', {
			method: 'POST',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify(payload)
		});

		const data = await res.json();
		if (!res.ok) {
			throw new Error(data.detail || data.message || 'Registration failed.');
		}
		return data;
	}

	/**
	 * Authenticate user credentials and establish session.
	 */
	static async login(payload: LoginRequest): Promise<LoginResponse> {
		const res = await fetch('/api/auth/login', {
			method: 'POST',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify(payload)
		});

		const data = await res.json();
		if (!res.ok) {
			throw new Error(data.detail || data.message || 'Authentication failed.');
		}
		return data;
	}

	/**
	 * Retrieve active session and user from HttpOnly cookie.
	 */
	static async getSession(): Promise<{ user: User | null; access_token: string | null }> {
		try {
			const res = await fetch('/api/auth/session');
			if (!res.ok) {
				return { user: null, access_token: null };
			}
			return await res.json();
		} catch {
			return { user: null, access_token: null };
		}
	}

	/**
	 * Explicitly refresh the access token using the HttpOnly cookie.
	 */
	static async refresh(): Promise<string> {
		const res = await fetch('/api/auth/refresh', {
			method: 'POST',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify({})
		});

		const data = await res.json();
		if (!res.ok) {
			throw new Error(data.detail || 'Session refresh expired.');
		}
		return data.access_token;
	}

	/**
	 * Terminate session and invalidate server-side tokens.
	 */
	static async logout(accessToken?: string | null): Promise<void> {
		const headers: Record<string, string> = {
			'Content-Type': 'application/json'
		};
		if (accessToken) {
			headers['Authorization'] = `Bearer ${accessToken}`;
		}

		await fetch('/api/auth/logout', {
			method: 'POST',
			headers
		});
	}

	/**
	 * Request a password reset instructions link.
	 */
	static async forgotPassword(email: string): Promise<ForgotPasswordResponse> {
		const res = await fetch('/api/auth/forgot-password', {
			method: 'POST',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify({ email })
		});

		const data = await res.json();
		if (!res.ok) {
			throw new Error(data.detail || data.message || 'Password reset request failed.');
		}
		return data;
	}

	/**
	 * Verify if a password reset token is valid.
	 */
	static async validateResetToken(token: string): Promise<ValidateResetTokenResponse> {
		const res = await fetch('/api/auth/validate-reset-token', {
			method: 'POST',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify({ token })
		});

		const data = await res.json();
		if (!res.ok) {
			return { valid: false, message: data.detail || 'Invalid or expired token.' };
		}
		return data;
	}

	/**
	 * Reset password using validated token.
	 */
	static async resetPassword(payload: ResetPasswordRequest): Promise<{ message: string }> {
		const res = await fetch('/api/auth/reset-password', {
			method: 'POST',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify(payload)
		});

		const data = await res.json();
		if (!res.ok) {
			throw new Error(data.detail || data.message || 'Failed to reset password.');
		}
		return data;
	}
}
