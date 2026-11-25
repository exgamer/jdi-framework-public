// Ends the session at the identity service, then drops the cookies
export default defineEventHandler(async (event) => {
  assertCsrf(event)
  const token = getCookie(event, SESSION_COOKIE)
  if (token) {
    await useIdentityClient(event).endSession(token)
  }

  clearSessionCookies(event)
  setResponseStatus(event, 204)

  return null
})
