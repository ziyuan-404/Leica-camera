package com.kobbin.leicaflavor;
public final class CameraOwnerHostTest {
  private static void require(boolean value) { if (!value) throw new AssertionError(); }
  private static String identity(long uid,long gid) {
    return "65086|361661|"+uid+"|"+gid+"|444|96460666|u:object_r:app_data_file:s0:c512,c768|1|1793433734";
  }
  public static void main(String[] args) {
    require(M10RResourceArchiveBootstrap.validCameraCacheOwner(10150,20150));
    require(M10RResourceArchiveBootstrap.validCameraCacheOwner(10153,20153));
    require(M10RResourceArchiveBootstrap.validCameraCacheOwner(110150,120150));
    require(!M10RResourceArchiveBootstrap.validCameraCacheOwner(10150,20153));
    require(!M10RResourceArchiveBootstrap.validCameraCacheOwner(1000,11000));
    require(M10RResourceArchiveBootstrap.wellFormedResourceIdentity(identity(10150,20150)));
    require(M10RResourceArchiveBootstrap.wellFormedResourceIdentity(identity(10153,20153)));
    require(!M10RResourceArchiveBootstrap.wellFormedResourceIdentity(identity(10150,20153)));
    require(!M10RResourceArchiveBootstrap.wellFormedResourceIdentity(identity(10150,20150).replace("|444|","|666|")));
    require(!M10RResourceArchiveBootstrap.wellFormedResourceIdentity(identity(10150,20150).replace("|1|179", "|2|179")));
    System.out.println("PASS device-specific UID/cache GID and identity validation");
  }
}
