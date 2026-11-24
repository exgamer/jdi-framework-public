// Tariffs of the admin panel: the admin API of the tariffs service with the administrator's token.
const base: string = import.meta.env.VITE_TARIFFS_URL;

export async function listTariffs(adminToken: string, page = 1): Promise<unknown> {
  const response = await fetch(`${base}/admin/v1/tariffs?page=${page}`, {
    headers: { Accept: 'application/json', Authorization: `Bearer ${adminToken}` },
  });
  if (!response.ok) {
    throw new Error(`tariffs: HTTP ${response.status}`);
  }
  return response.json();
}
