source("renv/activate.R")

# General options
options(tab.width = 2) 
options(width = 130)
options(graphics.record=TRUE)
options(warn=1)  # Warnings as they occur


# Function executed when project is loaded
.First <- function() {
  # Skip package-loading hooks during R CMD builds, checks, or non-interactive runs
  in_pkg_build <- nzchar(Sys.getenv("R_PACKAGE_NAME")) ||
    nzchar(Sys.getenv("PKG_BUILD_DIR")) ||
    nzchar(Sys.getenv("R_TESTS")) ||
    any(grepl("CMD (INSTALL|check|build|SHLIB)", commandArgs(), fixed = FALSE))
  
  if (!interactive() || in_pkg_build) {
    return(invisible(NULL))
  }
  
  # Project path
  ppath <<- normalizePath(getwd(), winslash = "/", mustWork = FALSE)

  # # Common colors for IMU axes
  xcol <<- "#ff7f0e"; ycol <<- "#2ca02c"; zcol <<- "#1f77b4"
  
  if (file.exists(file.path(ppath, "DESCRIPTION")) &&
      requireNamespace("imuCalibration", quietly = TRUE)) {
    suppressPackageStartupMessages(library(imuCalibration))
    
    ns <- asNamespace("imuCalibration")
    welcome_fn <- get0("generate_welcome_msg", envir = ns, mode = "function")
    if (is.function(welcome_fn)) {
      welcome_fn(
        path = ppath,
        host = Sys.info()[["nodename"]],
        os = Sys.info()[["sysname"]]
      )
    }
  }
}

.Last <- function(){ 
  cat("\nGoodbye at ", as.character(Sys.time()), ".\n",sep='')
}
