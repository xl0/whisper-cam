
for k in pads:
    for nm in "PN":
        print(k,nm,[round(length(paths[(k,nm,s)]),3) for s in "abc"], round(sum(length(paths[(k,nm,s)]) for s in "abc"),3))
