def dp(d, vec, acl=None):
    R = index_types.IndexDatapoint.Restriction
    return index_types.IndexDatapoint(
        datapoint_id=d["id"], feature_vector=norm(vec),
        restricts=[R(namespace="group", allow_list=acl or d["acl"]),     # folder ACL groups
                   R(namespace="status", allow_list=[d["status"]])])     # current | withdrawn

ids = ep.find_neighbors(deployed_index_id=DEPLOYED, queries=[norm(q)], num_neighbors=5,
                        filter=[Namespace("group", persona_groups, []),
                                Namespace("status", ["current"], [])])
