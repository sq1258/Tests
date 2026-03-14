CREATE SCHEMA `library` ;
CREATE TABLE `library`.`books` (
  `books_id` INT NOT NULL AUTO_INCREMENT,
  `title` VARCHAR(45) NOT NULL,
  `author` VARCHAR(45) NOT NULL,
  `publish_time` YEAR(4) NOT NULL,
  PRIMARY KEY (`books_id`));
CREATE TABLE `library`.`members` (
  `members_id` INT NOT NULL AUTO_INCREMENT,
  `name` VARCHAR(45) NOT NULL,
  `sign_date` DATE NOT NULL,
  `level` VARCHAR(45) NOT NULL,
  PRIMARY KEY (`members_id`));
INSERT INTO `library`.`books` (`books_id`, `title`, `author`, `publish_time`) VALUES ('1', '微观经济学', '曼昆', 1999);
INSERT INTO `library`.`books` (`books_id`, `title`, `author`, `publish_time`) VALUES ('2', '宏观经济学', '曼昆', 1999);
INSERT INTO `library`.`books` (`books_id`, `title`, `author`, `publish_time`) VALUES ('3', '数值逼近', '李庆祥', 2000);
