python figsrc/ch48.py
for f in manuscript/ch2[89].md manuscript/ch3*.md manuscript/ch4[0-7].md; do
  echo "$f $(grep -o -E 'Vertex AI|Agent Engine' $f | wc -l) \
$(grep -o -E 'Agent Runtime|Agent Search|Agent Retrieval|Memory Bank|Agent Gateway' $f | wc -l)"
done
