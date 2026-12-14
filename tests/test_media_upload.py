from media_upload import MediaUploadRequest, UploadPlan, build_upload_plan, finish_upload


class FakeStorage:
    def __init__(self):
        self.calls = []

    def create_bucket(self, name):
        self.calls.append(("bucket", name))

    def create_multipart(self, bucket, key, content_type):
        self.calls.append(("create", bucket, key, content_type))
        return {"upload_id": "up-42"}

    def complete_multipart(self, upload_id, parts):
        self.calls.append(("complete", upload_id, parts))
        return {"key": "reels/launch.mp4"}


def test_plan_creates_bucket_and_counts_parts():
    storage = FakeStorage()
    plan = build_upload_plan(MediaUploadRequest("media", "clip.mp4", 10, part_size=4), storage)
    assert plan == UploadPlan("up-42", (1, 2, 3), "clip.mp4")
    assert storage.calls[:2] == [("bucket", "media"), ("create", "media", "clip.mp4", "video/mp4")]


def test_finish_requires_all_etags_and_completes():
    storage = FakeStorage()
    plan = UploadPlan("up-42", (1, 2), "clip.mp4")
    assert finish_upload(plan, storage, ["a", "b"])["key"] == "reels/launch.mp4"
    assert storage.calls[-1][2] == [{"part_number": 1, "etag": "a"}, {"part_number": 2, "etag": "b"}]
