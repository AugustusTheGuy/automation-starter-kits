# Node maintenance hangs

The platform team cannot drain any node that runs `payments`. `kubectl drain` repeats "Cannot evict pod" until it times out. Maintenance has to work, and at least one payments pod must stay up while it does.
