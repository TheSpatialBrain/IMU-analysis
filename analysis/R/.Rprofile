source("renv/activate.R")

# General options
options(tab.width = 2) 
options(width = 130)
options(graphics.record=TRUE)
options(warn=1)  # Warnings as they occur


# Source scripts in all folders, subfolders etc of given project...
# ...ignoring folders called Executable(s) or Exe.
sourceall <- function(rd,ext=c('R','cpp'),verbose=F) {
  # rd = root directory; if not provided, will use current folder.
  if(missing(rd)) rd=getwd()
  if(missing(ext)) ext='R'
  # Start by sourcing code which may be stored in project root folder.
  source_files(tools::list_files_with_exts(rd,ext))
  # Then go recursively into folders.
  ld=list.dirs(paste(rd),full.names=F)  # dirs, subdirs etc in current dir.
  fd=ld[is.na(stringr::str_match(ld,"^[.].*"))]  # NOT hidden folders.
  fd=fd[!grepl('^.*([E,e]xecutable|[E,e]xec|[E,e]xe).*$',fd)] # Exclude path containing executables.
  if(ext=='R') fd=fd[!grepl('^.*(?i)[r]?cpp.*$',fd)] # Exclude path containing Rcpp code if looking at R script.
  for(d in fd[!fd=='']) {
    source_files(tools::list_files_with_exts(paste(rd,d,sep='/'),ext),verbose=verbose)
  }
}

# Companion function for sourceall()
source_files <- function(vf,verbose=F) {
  # vf = vector of file names (characters) given with full path.
  # Note: all files in vf are supposed to have the same extension.
  if(length(vf)>0) {
    ext=unique(tools::file_ext(vf))
    if(length(ext)>1) {
      stop('File names do not all have the same extension.')
    } else {
      bi=which(basename(tools::file_path_sans_ext(vf))=='sourceall')
      if(length(bi)>0) vf=vf[-bi]  # Exclude sourceall.R script.
      for(f in vf) {
        if(ext=='R') {
          if(verbose) cat('Sourcing ',f,'\n',sep='')
          source(f)
        }
        if(ext=='cpp') {
          # Case of cpp files is handled as follows.
          # cpp code MUST be inside a folder 'cpp' or 'Rcpp' (case ignored).
          # Example: ../cpp/utilities.cpp
          # If available, use compiled library for fast loading.
          # In folder ../cpp containing utilities.cpp, we expect to find:
          # ../cpp
          #    ├── utilities.cpp    # Rcpp code
          #    ├── utilities.so     # Dynamic library in Linux
          #    ├── utilities.dll    # Dynamic library in Windows
          #    └── utilities.cpp.R  # R wrapper for loading functions.
          # These files are generated using sourceCPP('utilities.cpp',cacheDir=)
          # Use custom cacheDir to retrieve the dynamic library and R wrapper.
          Rwrapper=paste0(f,'.R')
          if(Sys.info()["sysname"]=="Windows") dynlib_ext='dll'
          if(Sys.info()["sysname"]=="Linux") dynlib_ext='so'
          dynlib=paste0(tools::file_path_sans_ext(f),dynlib_ext)
          # Case compiled code and wrapper exist:
          if(file.exists(Rwrapper) & file.exists(dynlib)) {
            if(verbose) cat('Loading ',dynlib,'\n',sep='')
            source(Rwrapper)  # Rwrapper must contain a function called dynload_utilities()
            eval(parse(text=paste0('dynload_',basename(tools::file_path_sans_ext(f)),'(dynlib)')))
          } else {
            # Case compiled code and wrapper do not exist:
            if(verbose) cat('Sourcing ',f,'\n',sep='')
            Rcpp::sourceCpp(f)
          }
        }
      }
    }
  }
}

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
.First <- function(){
  
  # Project path as global variable
  ppath <<- getwd()
  
  # Identify computer
  cname <<- Sys.info()['nodename']  # Computer name
  osname <<- Sys.info()['sysname']  # OS
  
  # Get list of required packages
  library(utils)
  requirements_txt <- paste(ppath,'requirements.txt',sep='/')
  if(!file.exists(requirements_txt)) return('File requirements.txt not found!')
  packages <- utils::read.table(requirements_txt,header=F)$V1
  
  # Load required packages silently
  suppressMessages(library(easypackages))
  suppressMessages(libraries(packages))
  
  # Source R and CPP scripts
  sourceall(paste(ppath,'R',sep='/'),ext='R')
  sourceall(paste(ppath,'R',sep='/'),ext='cpp')
  
  # Register the documentation from man/
  suppressWarnings(devtools::load_all())
  
  # Common colors for IMU axes
  xcol <<- '#ff7f0e'; ycol <<- '#2ca02c'; zcol <<- '#1f77b4'
  
  # Generate welcome message
  generate_welcome_msg()
  
}

.Last <- function(){ 
  cat("\nGoodbye at ", as.character(Sys.time()), ".\n",sep='')
}
