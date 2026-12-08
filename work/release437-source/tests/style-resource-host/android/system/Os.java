package android.system;

import java.io.FileDescriptor;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.nio.file.attribute.FileTime;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class Os {
    private static final Map<FileDescriptor, RandomAccessFile> handles = new ConcurrentHashMap<>();
    private static final Map<FileDescriptor, Path> paths = new ConcurrentHashMap<>();
    private static final Map<Path, Long> groups = new ConcurrentHashMap<>();
    public static volatile Path blockedPath;
    public static volatile Path wrongOwner, wrongLabel;
    public static CountDownLatch openEntered, openAllowed;
    public static final byte[] LABEL = "u:object_r:app_data_file:s0:c234,c256,c512,c768".getBytes(StandardCharsets.UTF_8);

    private static ErrnoException io(Exception cause) {
        return new ErrnoException(cause.toString(), cause instanceof NoSuchFileException ? OsConstants.ENOENT
                : cause instanceof FileAlreadyExistsException ? OsConstants.EEXIST : 1);
    }

    public static StructStat lstat(String name) throws ErrnoException {
        Path path = Paths.get(name);
        try {
            Map<String, Object> stat = Files.readAttributes(path, "unix:*", LinkOption.NOFOLLOW_LINKS);
            StructStat out = new StructStat();
            out.st_dev = ((Number)stat.get("dev")).longValue();
            out.st_ino = ((Number)stat.get("ino")).longValue();
            out.st_mode = ((Number)stat.get("mode")).intValue();
            out.st_size = ((Number)stat.get("size")).longValue();
            out.st_nlink = ((Number)stat.get("nlink")).longValue();
            out.st_mtime = ((FileTime)stat.get("lastModifiedTime")).to(TimeUnit.SECONDS);
            out.st_uid = path.equals(wrongOwner) ? 12222 : 10234;
            out.st_gid = groups.getOrDefault(path, 20234L);
            return out;
        } catch (Exception error) { throw io(error); }
    }
    public static StructStat fstat(FileDescriptor descriptor) throws ErrnoException {
        return lstat(paths.get(descriptor).toString());
    }
    public static int getegid() { return 10234; }
    public static byte[] getxattr(String path, String key) {
        return Paths.get(path).equals(wrongLabel)
                ? "u:object_r:app_data_file:s0:c12,c34".getBytes(StandardCharsets.UTF_8) : LABEL.clone();
    }

    public static FileDescriptor open(String name, int flags, int mode) throws ErrnoException {
        Path path = Paths.get(name);
        try {
            if (path.equals(blockedPath)) {
                blockedPath = null;
                openEntered.countDown();
                if (!openAllowed.await(10, TimeUnit.SECONDS)) throw new IOException("worker did not resume");
            }
            if ((flags & OsConstants.O_NOFOLLOW) != 0 && Files.isSymbolicLink(path)) throw new IOException("symlink");
            if ((flags & OsConstants.O_CREAT) != 0 && (flags & OsConstants.O_EXCL) != 0) {
                Files.createFile(path);
                chmod(name, mode);
                long group = (lstat(path.getParent().toString()).st_mode & 02000) != 0
                        ? lstat(path.getParent().toString()).st_gid : getegid();
                groups.put(path, group);
            }
            if (Files.isDirectory(path)) return new FileDescriptor();
            RandomAccessFile file = new RandomAccessFile(path.toFile(), (flags & 3) == 0 ? "r" : "rw");
            FileDescriptor descriptor = file.getFD();
            handles.put(descriptor, file);
            paths.put(descriptor, path);
            return descriptor;
        } catch (Exception error) { throw io(error); }
    }
    public static void close(FileDescriptor descriptor) throws ErrnoException {
        try { RandomAccessFile file = handles.remove(descriptor); if (file != null) file.close(); }
        catch (IOException error) { throw io(error); }
        finally { paths.remove(descriptor); }
    }
    public static void fsync(FileDescriptor descriptor) throws ErrnoException {
        try { if (descriptor.valid()) descriptor.sync(); }
        catch (IOException error) { throw io(error); }
    }
    public static void chmod(String name, int mode) throws ErrnoException {
        try { Files.setAttribute(Paths.get(name), "unix:mode", mode); }
        catch (IOException error) { throw io(error); }
    }
    public static void mkdir(String name, int mode) throws ErrnoException {
        try {
            Path path = Files.createDirectory(Paths.get(name));
            chmod(name, mode);
            groups.put(path, (lstat(path.getParent().toString()).st_mode & 02000) != 0
                    ? lstat(path.getParent().toString()).st_gid : (long)getegid());
        } catch (Exception error) { throw io(error); }
    }
    public static void remove(String name) throws ErrnoException {
        try { Path path = Paths.get(name); Files.delete(path); groups.remove(path); }
        catch (IOException error) { throw io(error); }
    }
}
