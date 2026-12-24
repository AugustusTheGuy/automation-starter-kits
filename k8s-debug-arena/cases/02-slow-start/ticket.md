# The search service never becomes available

`search` loads its index for about 20 seconds when it starts. After a move to smaller machines it restarts forever and never answers. It must still be restarted automatically if it hangs later on.
