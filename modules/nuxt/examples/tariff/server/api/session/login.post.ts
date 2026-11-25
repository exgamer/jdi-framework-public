import { z } from 'zod'

const credentialsSchema = z.object({
  email: z.email().max(254),
  password: z.string().min(1).max(256)
})

// Exchanges credentials for a session and keeps its token in an httpOnly cookie
export default defineEventHandler(async (event) => {
  const credentials = await readValidatedBody(event, credentialsSchema.parse)
  const created = await useIdentityClient(event).createSession(credentials)
  if (!created) {
    return apiError(event, 422, 'invalid_credentials', 'Wrong email or password')
  }

  setSessionCookies(event, created.token, created.expires_in)
  setResponseStatus(event, 204)

  return null
})
