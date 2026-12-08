package android.graphics;

/** Input RGBA has already been converted to one profile by LittleCMS. */
public enum ColorSpace {
    COMMON_RGB;

    public enum Model { RGB }
    public Model getModel() { return Model.RGB; }
}
