# APP-2: word_count counts empty strings between spaces

Branch `fix/app-2` (pushed, not merged).

Target test `test_word_count` now passes. Full suite: 1 failed, 1 passed in 0.02s.

The patch was proposed by qwen2.5:3b and accepted only because the tests passed. A person still reviews and merges.

```diff
diff --git a/textutil.py b/textutil.py
index 4af3f6d..4385eff 100644
--- a/textutil.py
+++ b/textutil.py
@@ -3,4 +3,5 @@ def slugify(title):
     return title.lower().replace(" ", "-")

 def word_count(text):
-    return len(text.split(" "))
+    words = text.split()
+    return len(words)
```
