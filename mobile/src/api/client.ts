const API_URL = process.env.EXPO_PUBLIC_API_URL;

export async function isServiceAvailable(): Promise<boolean> {
  if (!API_URL) {
    return false;
  }
  try {
    const response = await fetch(`${API_URL}/api/v1/health`);
    return response.ok;
  } catch {
    return false;
  }
}
