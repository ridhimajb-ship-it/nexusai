from qdrant_client import QdrantClient, models as m
from importlib.metadata import version
q=QdrantClient(":memory:")
q.create_collection("probe",vectors_config={"d":m.VectorParams(size=2,distance="Cosine")},sparse_vectors_config={"s":m.SparseVectorParams(modifier=m.Modifier.IDF)})
v=m.SparseVector(indices=[1],values=[1.])
q.upsert("probe",[m.PointStruct(id=1,vector={"d":[1.,0.],"s":v},payload={"workspace_id":"demo"})])
f=m.Filter(must=[m.FieldCondition(key="workspace_id",match=m.MatchValue(value="demo"))])
assert q.query_points("probe",query=v,using="s",query_filter=f).points[0].id==1
print(version("qdrant-client"),q.query_points("probe",prefetch=[m.Prefetch(query=x,using=k,filter=f) for x,k in [(v,"s"),([1.,0.],"d")]],query=m.FusionQuery(fusion=m.Fusion.RRF),query_filter=f).points)
q.close()
