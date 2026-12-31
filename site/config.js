// Each stays empty until Duff's account for it exists. Empty = nothing is loaded and no address is collected.
window.STUDIO = {
  signupAction: "",   // form POST URL from a free provider with double opt-in and unsubscribe
  analyticsSrc: "",   // cookie-free analytics script URL
  analyticsSite: ""   // value for data-goatcounter, if that provider is used
};
// Studio comments (giscus). All four are needed. While any is empty, "About the studio" stays hidden.
// The IDs come from https://giscus.app once the repo is public, has Discussions on and has the giscus app installed.
window.STUDIO.talk = {
  repo: "",           // owner/name of the comments-only repo, never a game repo
  repoId: "",
  category: "",       // an Announcements-type category, so visitors can comment but not open threads
  categoryId: ""
};
