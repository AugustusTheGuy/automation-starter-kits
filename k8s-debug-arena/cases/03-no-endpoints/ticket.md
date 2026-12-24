# The shop is down but every pod is healthy

`curl http://shop` fails from inside the cluster. All pods are running and ready. There is also a `shop-worker` deployment, which does not serve web pages.
