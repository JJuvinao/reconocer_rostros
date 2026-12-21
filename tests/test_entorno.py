def test_face_recognition_y_dlib_se_importan():
    import dlib
    import face_recognition

    assert face_recognition is not None
    assert dlib.__version__
