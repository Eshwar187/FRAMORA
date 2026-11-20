import { json } from '@sveltejs/kit';
import type { RequestHandler } from './$types';
import { callBackendApi } from '$lib/server/backend';

export const POST: RequestHandler = async ({ request }) => {
	const body = await request.json();
	const result = await callBackendApi('/api/auth/forgot-password', {
		method: 'POST',
		body: JSON.stringify(body)
	});

	return json(result.data, { status: result.status });
};
