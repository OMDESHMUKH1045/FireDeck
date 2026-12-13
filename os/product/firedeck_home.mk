# Include this fragment from an Android TV product definition after adding tv/app
# to PRODUCT_SOONG_NAMESPACES. It does not claim hardware image support.
PRODUCT_SOONG_NAMESPACES += tv/app
PRODUCT_PACKAGES += FireDeckHome
