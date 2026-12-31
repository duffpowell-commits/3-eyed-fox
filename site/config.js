// An empty value = nothing is loaded and no address is collected. Fill each only once its account exists.
window.STUDIO = {
  signupAction: "",   // form POST URL from a free provider with double opt-in and unsubscribe
  analyticsSrc: "https://gc.zgo.at/count.js",   // GoatCounter: cookie-free visitor counter
  analyticsSite: "https://3idfoxstudios.goatcounter.com/count"   // numbers: https://3idfoxstudios.goatcounter.com
};
// Studio comments (giscus). All four are needed. While any is empty, "About the studio" stays hidden.
// The IDs come from https://giscus.app once the repo is public, has Discussions on and has the giscus app installed.
window.STUDIO.talk = {
  repo: "",           // owner/name of the comments-only repo, never a game repo
  repoId: "",
  category: "",       // an Announcements-type category, so visitors can comment but not open threads
  categoryId: ""
};
