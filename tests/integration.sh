set -ex #-e stands for error, stops script if there are any errors. -x prints each command before executing it.
curl -sfS http://127.0.0.1:8080/ > /dev/null 
curl -sfS http://127.0.0.1:8080/login > /dev/null 
curl -sfS http://127.0.0.1:8080/logout > /dev/null 