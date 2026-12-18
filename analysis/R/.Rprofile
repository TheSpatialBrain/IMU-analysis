source("renv/activate.R")

# General options
options(tab.width = 2) 
options(width = 130)
options(graphics.record=TRUE)
options(warn=1)  # Warnings as they occur


# Welcome message upon project loading. 
generate_welcome_msg <- function(msg_list) {
  # msg_list = list of messages to append to default welcome message
  default_list=list('name'='Project name: IMU-calibration',
                    'date'=paste0('Welcome at ',as.character(Sys.time()),' on ',Sys.info()['nodename']))
  if(!missing(msg_list)) str_list=c(default_list,msg_list) else str_list=default_list
  for(i in 1:length(str_list)) str_list[[i]]=paste0('# ',str_list[[i]])
  n=max(unlist(lapply(str_list,nchar)))
  for(i in 1:length(str_list)) {
    while(nchar(str_list[[i]])<n+1) str_list[[i]]=paste0(str_list[[i]],' ')
  }
  for(i in 1:length(str_list)) str_list[[i]]=paste0(str_list[[i]],'#\n')
  sepline=paste0(paste(rep('#',n+2),collapse=''),'\n')
  str_list=c(sepline,str_list,sepline)
  for(i in 1:length(str_list)) cat(str_list[[i]])
}

# Function executed when project is loaded
.First <- function() {
  # Skip package-loading hooks during R CMD builds, checks, or non-interactive runs
  in_pkg_build <- nzchar(Sys.getenv("R_PACKAGE_NAME")) ||
    nzchar(Sys.getenv("PKG_BUILD_DIR")) ||
    any(grepl("CMD (INSTALL|check|build|SHLIB)", commandArgs(), fixed = FALSE))
  
  if (!interactive() || in_pkg_build) {
    return(invisible(NULL))
  }
  
  # Project path and host metadata
  ppath <<- getwd()
  cname <<- Sys.info()[["nodename"]] # Computer name
  osname <<- Sys.info()[["sysname"]] # OS
  
  # Common colors for IMU axes
  xcol <<- "#ff7f0e"; ycol <<- "#2ca02c"; zcol <<- "#1f77b4"
  
  # Load required packages from requirements.txt (if present)
  requirements_txt <- file.path(ppath, "requirements.txt")
  if (file.exists(requirements_txt)) {
    packages <- utils::read.table(requirements_txt, header = FALSE)$V1
    if (requireNamespace("easypackages", quietly = TRUE)) {
      suppressMessages(easypackages::libraries(packages))
    }
  }
  
  # Attach the package from the library when installed; during active C++/R edits,
  # run devtools::load_all() / pkgload::load_all() manually in the console instead.
  if (file.exists(file.path(ppath, "DESCRIPTION")) &&
      requireNamespace("imuCalibration", quietly = TRUE)) {
    suppressPackageStartupMessages(library(imuCalibration))
  }
  
  # Generate welcome message if available
  if (exists("generate_welcome_msg", mode = "function")) {
    generate_welcome_msg()
  }
}

.Last <- function(){ 
  cat("\nGoodbye at ", as.character(Sys.time()), ".\n",sep='')
}
