// Current administrator for the browser: the session token never leaves the server
export default defineEventHandler(async (event) => {
  const token = getCookie(event, SESSION_COOKIE)
  if (!token) {
    return { data: null }
  }

  const session = await useIdentityClient(event).currentSession(token)
  if (!session) {
    clearSessionCookies(event)

    return { data: null }
  }

  return { data: { admin: session.admin, permissions: session.permissions } }
})
