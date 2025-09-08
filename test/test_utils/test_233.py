cnt = 0
res = 1
while True:
    cnt += 1
    res = 1.01 * res
    if res > 1.15:
        break
print(res)
print(cnt)
