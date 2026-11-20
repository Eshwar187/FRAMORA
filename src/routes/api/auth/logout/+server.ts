import { json } from '@sveltejs/kit';
import type { RequestHandler } from './$types';
import { callBackendApi } from '$lib/server/backend';

export const POST: RequestHandler = async ({ request, cookies }) => {
	const refreshToken = cookies.get('framora_refresh_token');
	const authHeader = request.headers.get('authorization');

	const headers: Record<string, string> = {};
	if (authHeader) {
		headers['Authorization'] = authHeader;
	}

	const bodyPayload: Record<string, any> = {};
	if (refreshToken) {
		bodyPayload['refresh_token'] = refreshToken;
	}

	// Always invalidate cookie in browser
	cookies.delete('framora_refresh_token', { path: '/' });

	// Invalidate on backend
	await callBackendApi('/api/auth/logout', {
		method: 'POST',
		headers,
		body: JSON.stringify(bodyPayload)
	});

	return json({ status: 'success', message: 'Successfully logged out.' });
};
