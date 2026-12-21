# Maintainer script: sync_project() -----------------------------------------
#
# Not part of the imuAnalysis package (dev/ is excluded from package builds),
# so it can be used before the package is installed. From the package root
# (analysis/R):
#
#   source("dev/sync_project.R")
#   sync_project()
#
# Requires the maintainer packages attachment, desc, devtools and renv.

#' Synchronize Package Metadata, Documentation, and Build
#'
#' Updates `DESCRIPTION` dependencies from source usage while keeping
#' maintainer/workflow packages out of `Imports`, preserving optional packages
#' such as `rgl` in `Suggests`, registering `Rcpp` under `LinkingTo` and `Imports`,
#' regenerating the `Rcpp` exports and `roxygen2` documentation, unloading any active `imuAnalysis` namespace before
#' reinstalling from the local source tree without `pak` dependency checks,
#' and optionally snapshotting an explicit `renv` lockfile when `DESCRIPTION`
#' changes.
#'
#' @param snapshot Logical scalar. If `TRUE` and `DESCRIPTION` changed during
#'   synchronization, calls [renv::snapshot()] with `type = "explicit"` and
#'   `prompt = FALSE` to record the updated environment. Defaults to `FALSE`.
#'
#' @return Invisibly returns `NULL` after running the synchronization and
#'   installation steps.
#'
#' @details
#' Intended for interactive maintainer workflows in the package root
#' (`analysis/R`), not for runtime calls inside package functions. Maintainer
#' helpers (`attachment`, `desc`, `devtools`, `renv`) are ignored during
#' `attachment::att_amend_desc()` and removed from `Imports` so runtime
#' installation on fresh machines stays lean, while `rgl` is kept in
#' `Suggests`. `devtools::install()` is called with `dependencies = FALSE` to
#' avoid `pak` system-package prompts during local rebuilds.
#'
#' @seealso [attachment::att_amend_desc()], [Rcpp::compileAttributes()],
#'   [devtools::document()], [devtools::install()], [renv::snapshot()]
#'
#' @examples
#' \dontrun{
#' source("dev/sync_project.R")
#' sync_project()
#' sync_project(snapshot = TRUE)
#' }
sync_project <- function(snapshot = FALSE) {
  dev_pkgs <- c("attachment", "desc", "devtools", "renv")
  optional_pkgs <- c("rgl")
  
  before_desc <- paste(readLines("DESCRIPTION", warn = FALSE), collapse = "\n")
  
  attachment::att_amend_desc(
    pkg_ignore = dev_pkgs,
    extra.suggests = optional_pkgs,
    update.config = TRUE
  )
  
  # Ensure dev/optional packages are not left in Imports if previously added
  d <- desc::description$new("DESCRIPTION")
  for (pkg in c(dev_pkgs, optional_pkgs)) {
    d$del_dep(pkg, type = "Imports")
  }
  for (pkg in optional_pkgs) {
    d$set_dep(pkg, type = "Suggests")
  }
  # Compiled code (src/ahrs.cpp): Rcpp must be under LinkingTo and Imports
  d$set_dep("Rcpp", type = "LinkingTo")
  d$set_dep("Rcpp", type = "Imports")
  d$write("DESCRIPTION")
  
  after_desc <- paste(readLines("DESCRIPTION", warn = FALSE), collapse = "\n")
  
  # Regenerate R/RcppExports.R and src/RcppExports.cpp from the
  # [[Rcpp::export]] tags in src/*.cpp, then the documentation
  Rcpp::compileAttributes()
  devtools::document()
  
  if ("package:imuAnalysis" %in% search()) {
    try(detach("package:imuAnalysis", unload = TRUE, character.only = TRUE), silent = TRUE)
  }
  if (isNamespaceLoaded("imuAnalysis")) {
    try(unloadNamespace("imuAnalysis"), silent = TRUE)
  }
  
  devtools::install(build = FALSE, upgrade = FALSE, dependencies = FALSE)
  
  if (snapshot && !identical(before_desc, after_desc)) {
    renv::snapshot(type = "explicit", prompt = FALSE)
  }
  
  invisible(NULL)
}
